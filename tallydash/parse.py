"""Read and flatten Tally XML exports into tables.

Tally exports are UTF-16 XML with control-character entities (&#4; etc.) that
break normal XML parsers. We clean them, split the transactions file into
shards on <TALLYMESSAGE> boundaries, parse shards in parallel processes, then
merge the shards back with consistent ids.

Every XML element becomes a row in a table named after its path, e.g.
  VOUCHER                         one row per voucher
  VOUCHER.ALLLEDGERENTRIES        one row per ledger line
  VOUCHER.ALLLEDGERENTRIES.BILLALLOCATIONS
Each row carries _ID (row number in its table), _PARENT_ID (row in the parent
table) and _ROOT_ID (row in the top-level table, e.g. the voucher).
"""
import collections
import concurrent.futures as cf
from concurrent.futures.process import BrokenProcessPool
import os
import pickle
import re

BAD_DEC = re.compile(r'&#0*([0-8]|1[124-9]|2[0-9]|3[01]);')
BAD_HEX = re.compile(r'&#x0*([0-8]|[bcBC]|1[0-9a-fA-F]);')
BAD_RAW = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]')
COMPANY_RE = re.compile(r'<SVCURRENTCOMPANY>([^<]+)</SVCURRENTCOMPANY>')


def read_clean(path):
    """Return the file as clean text (handles UTF-16 and UTF-8). Stops with a plain message on non-XML input."""
    with open(path, 'rb') as f:
        b = f.read()
    name = os.path.basename(path)
    fix = "In Tally, export again with File format = XML (Data Interchange)."
    if not b.strip(b"\x00 \r\n\t\xff\xfe"):
        raise SystemExit(f"{name} is empty. {fix}")
    if b[:4] == b"PK\x03\x04":
        raise SystemExit(f"{name} is an Excel (.xlsx) file, not an XML export. {fix}")
    if b[:4] == b"\xd0\xcf\x11\xe0":
        raise SystemExit(f"{name} is an old-format Excel file, not an XML export. {fix}")
    if b[:4] == b"%PDF":
        raise SystemExit(f"{name} is a PDF, not an XML export. {fix}")
    if b[:2] in (b'\xff\xfe', b'\xfe\xff'):
        s = b.decode('utf-16')
    elif len(b) > 3 and b[1:2] == b'\x00' and b[3:4] == b'\x00':
        s = b.decode('utf-16-le')          # UTF-16 without a BOM
    else:
        s = b.decode('utf-8-sig', errors='replace')
    head = s[:2000].lstrip().lower()
    if head.startswith('<html') or '<html' in head[:300] or head.startswith('<!doctype html'):
        raise SystemExit(f"{os.path.basename(path)} is an HTML report, not an XML export. In Tally, export again with "
                         "File format = XML (Data Interchange).")
    if not head.startswith('<'):
        raise SystemExit(f"{os.path.basename(path)} does not look like XML (Excel/ASCII/PDF?). In Tally, export again with "
                         "File format = XML (Data Interchange).")
    if '<tallymessage' not in s[:2_000_000].lower():
        if '<dspvch' in s[:200_000].lower() or '<dspacc' in s[:200_000].lower():
            raise SystemExit(f"{os.path.basename(path)} is a Tally report exported as XML, not data. Use Alt+E > Masters / "
                             "Transactions (or Day Book > Export) with File format = XML (Data Interchange).")
        raise SystemExit(f"{os.path.basename(path)} is XML but not a Tally data export (no TALLYMESSAGE). Use File format = "
                         "XML (Data Interchange).")
    s = BAD_DEC.sub('', s)
    s = BAD_HEX.sub('', s)
    s = BAD_RAW.sub('', s)
    # the XML declaration may still say UTF-16; we re-encode as UTF-8 later
    s = re.sub(r'^\s*<\?xml[^>]*\?>', '', s)
    return s


def company_name(text):
    """All distinct company names named in the export, joined with ' / '."""
    names = []
    for m in COMPANY_RE.finditer(text):
        n = m.group(1).strip()
        if n and n not in names:
            names.append(n)
    return " / ".join(names)


def shard_text(s, n):
    """Split one ENVELOPE into n well-formed envelopes on TALLYMESSAGE boundaries."""
    starts = [m.start() for m in re.finditer(r'<TALLYMESSAGE[ >]', s)]
    if len(starts) < 2 or n <= 1:
        return [s]
    end = s.rfind('</TALLYMESSAGE>') + len('</TALLYMESSAGE>')
    per = max(1, len(starts) // n)
    cuts = starts[::per][:n] + [end]
    return ['<ENVELOPE><BODY><DATA>' + s[cuts[i]:cuts[i + 1]] + '</DATA></BODY></ENVELOPE>'
            for i in range(len(cuts) - 1)]


def _parse_xml(s):
    try:
        from lxml import etree
        root = etree.fromstring(s.encode('utf-8'), etree.XMLParser(huge_tree=True, recover=True))
    except ImportError:
        import xml.etree.ElementTree as ET
        root = ET.fromstring(s)
    if root is None:
        raise ValueError("The file could not be read as XML. Export again with File format = XML (Data Interchange).")
    return root


def _local(tag):
    """Drop Tally's default namespace but keep others visible (UDF:AMOUNT must not overwrite AMOUNT)."""
    if tag.startswith('{'):
        ns, local = tag[1:].split('}', 1)
        return local if not ns or ns.lower() in ('', 'tallyudf_default') else ('UDF:' + local if 'udf' in ns.lower() else local)
    return tag


SINGLE = {'AMOUNT', 'DATE', 'LEDGERNAME', 'VOUCHERTYPENAME', 'GUID', 'OPENINGBALANCE', 'PARENT', 'BILLTYPE'}


def flatten_text(s):
    tables = collections.OrderedDict()
    seen = set()
    dups = 0

    def tbl(n):
        if n not in tables:
            tables[n] = {'cols': collections.OrderedDict((c, 1) for c in ('_ID', '_PARENT_ID', '_ROOT_ID')), 'rows': []}
        return tables[n]

    def is_el(c):
        return isinstance(c.tag, str)

    def has_el(e):
        return any(is_el(c) for c in e)

    def simple_list(e):
        """NAME.LIST holding only <NAME> leaves -> store as 'a | b'. Other lists become child tables."""
        t = _local(e.tag)
        if not t.upper().endswith('.LIST'):
            return None
        base = t[:-5]
        names = set()
        for c in e:
            if not is_el(c):
                continue
            if has_el(c):
                return None
            names.add(_local(c.tag))
        return base if names == {base} else None

    def add(e, name, pid, rid):
        t = tbl(name)
        myid = len(t['rows']) + 1
        rec = {'_ID': myid}
        if pid:
            rec['_PARENT_ID'] = pid
        rid = rid or myid
        rec['_ROOT_ID'] = rid

        def setv(k, v):
            t['cols'][k] = 1
            if k in rec:
                if k.upper() in SINGLE:
                    return            # never merge two amounts/dates/names into one text
                rec[k] = rec[k] + ' | ' + v
            else:
                rec[k] = v

        for k, v in e.attrib.items():
            if v:
                setv('@' + _local(k), v)
        t['rows'].append(rec)
        for c in e:
            if not is_el(c):
                continue
            tag = _local(c.tag)
            if has_el(c):
                sl = simple_list(c)
                if sl:
                    v = ' | '.join((x.text or '').strip() for x in c if is_el(x) and (x.text or '').strip())
                    if v:
                        setv(sl, v)
                else:
                    sub = tag[:-5] if tag.upper().endswith('.LIST') else tag
                    add(c, name + '.' + sub, myid, rid)
            else:
                v = (c.text or '').strip()
                if v:
                    setv(tag, v)

    root = _parse_xml(s)
    for msg in root.iter('TALLYMESSAGE'):
        for ch in msg:
            if not is_el(ch):
                continue
            tag = _local(ch.tag)
            key = (tag, ch.findtext('GUID') or ch.get('NAME'))
            if key[1] and key in seen:
                dups += 1
                continue
            seen.add(key)
            add(ch, tag.upper(), 0, 0)
    return tables, seen, dups


def merge(parts):
    """Merge shard tables, offsetting ids so parent/root links stay valid; drop cross-shard duplicates."""
    out = collections.OrderedDict()
    seen = set()
    dups = 0
    for tables, _keys, d in parts:
        dups += d
        off = {n: len(out[n]['rows']) if n in out else 0 for n in tables}
        skip_roots = collections.defaultdict(set)
        for n, t in tables.items():
            if '.' in n:
                continue
            for r in t['rows']:
                k = (n, r.get('GUID') or r.get('@NAME'))
                if k[1] and k in seen:
                    skip_roots[n].add(r['_ID'])
                    dups += 1
                else:
                    seen.add(k)
        for n, t in tables.items():
            root = n.split('.')[0]
            parent = n.rsplit('.', 1)[0]
            o = out.setdefault(n, {'cols': collections.OrderedDict(), 'rows': []})
            o['cols'].update(t['cols'])
            for r in t['rows']:
                if r['_ROOT_ID'] in skip_roots.get(root, ()):
                    continue
                r = dict(r)
                r['_ID'] += off[n]
                r['_ROOT_ID'] += off.get(root, 0)
                if '_PARENT_ID' in r:
                    r['_PARENT_ID'] += off.get(parent, 0)
                o['rows'].append(r)
    return out, dups


def _job(text):
    return flatten_text(text)


FILES = [("txn", "Transactions"), ("masters", "Opening masters"), ("closing", "Closing masters")]


class _Inline:
    """Same interface as a process pool, but runs in this process (slower, always available)."""
    class _Done:
        def __init__(self, v):
            self.v = v

        def result(self):
            return self.v

    def submit(self, fn, *a):
        return self._Done(fn(*a))

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def parse_files(txn_path, masters_path, work, shards=4, log=print, closing_path=None, progress=None):
    """Parse the exports and pickle them to work/. Returns (T, M, MC, companies)."""
    os.makedirs(work, exist_ok=True)
    for f in ("txn.pkl", "masters.pkl", "closing.pkl"):
        if os.path.exists(os.path.join(work, f)):
            os.remove(os.path.join(work, f))
    paths = {"txn": txn_path, "masters": masters_path, "closing": closing_path}
    try:
        with cf.ProcessPoolExecutor(max_workers=max(2, shards)) as ex:
            result, companies = _parse_with(ex, paths, work, shards, log, progress)
    except (BrokenProcessPool, OSError) as e:
        if isinstance(e, FileNotFoundError):
            raise
        # antivirus or low memory can stop the helper processes; one process is slower but works
        log(f"Parallel reading was interrupted ({type(e).__name__}); reading one part at a time instead.")
        result, companies = _parse_with(_Inline(), paths, work, 1, log, progress)
    with open(os.path.join(work, "meta.pkl"), "wb") as f:
        pickle.dump({"companies": companies}, f)
    return result.get("txn"), result.get("masters"), result.get("closing"), companies


def _parse_with(ex, paths, work, shards, log, progress):
    companies, jobs, result = {}, {}, {}
    for label, title in FILES:
        path = paths[label]
        if not path:
            continue
        if progress:
            progress(f"Reading {title}")
        s = read_clean(path)
        companies[title] = company_name(s)
        parts = shard_text(s, shards if label == "txn" else 1)
        jobs[label] = [ex.submit(_job, p) for p in parts]
        log(f"{title}: {os.path.basename(path)} -> {len(parts)} part(s), {len(s) / 1e6:.1f}M characters")
        del s, parts
    for label, futs in jobs.items():
        if progress:
            progress(f"Parsing {dict(FILES)[label]}")
        tables, dups = merge([f.result() for f in futs])
        result[label] = tables
        with open(os.path.join(work, label + ".pkl"), "wb") as f:
            pickle.dump(tables, f)
        tops = ", ".join(f"{k}={len(v['rows'])}" for k, v in tables.items() if "." not in k)
        log(f"{dict(FILES)[label]}: {tops}" + (f"; {dups} duplicate(s) skipped" if dups else ""))
    return result, companies


def load_work(work):
    def ld(n):
        with open(os.path.join(work, n), 'rb') as f:
            return pickle.load(f)
    meta = ld('meta.pkl') if os.path.exists(os.path.join(work, 'meta.pkl')) else {}
    closing = ld('closing.pkl') if os.path.exists(os.path.join(work, 'closing.pkl')) else None
    return ld('txn.pkl'), ld('masters.pkl'), closing, meta.get('companies', {})
