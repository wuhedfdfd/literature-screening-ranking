"""Standard-library SVG inventory and narrow, explicit presentation patching."""
import argparse
import collections
import hashlib
import json
import re
from pathlib import Path
import xml.etree.ElementTree as ET

ALLOWED = {'fill', 'stroke', 'stroke-width', 'stroke-linecap', 'stroke-linejoin',
           'font-family', 'font-size', 'font-weight', 'font-style', 'opacity',
           'fill-opacity', 'stroke-opacity'}
ET.register_namespace('', 'http://www.w3.org/2000/svg')

def read(path):
    data = Path(path).read_bytes()
    if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():
        raise ValueError('DTD/entities not supported')
    root = ET.fromstring(data)
    if root.tag.split('}')[-1] != 'svg':
        raise ValueError('root is not SVG')
    return data, root

def inventory(path):
    data, root = read(path)
    ids = [e.get('id') for e in root.iter() if e.get('id')]
    refs = []
    for e in root.iter():
        for k, v in e.attrib.items():
            if k.split('}')[-1] == 'href':
                refs.append(v)
            refs.extend('#' + x for x in re.findall(r'url\(\s*[\"\']?#([^\s)\"\']+)', v))
        if e.tag.split('}')[-1] == 'style':
            refs.extend('#' + x for x in re.findall(r'url\(\s*[\"\']?#([^\s)\"\']+)', e.text or ''))
    return {'sha256': hashlib.sha256(data).hexdigest(),
            'canvas': {k: root.get(k) for k in ['width', 'height', 'viewBox']},
            'elements': dict(collections.Counter(e.tag.split('}')[-1] for e in root.iter())),
            'texts': [''.join(e.itertext()) for e in root.iter() if e.tag.split('}')[-1] == 'text'],
            'ids': ids, 'duplicate_ids': [k for k, n in collections.Counter(ids).items() if n > 1],
            'references': refs, 'unresolved_local': [x for x in refs if x.startswith('#') and x[1:] not in ids],
            'presentation': [{'id': e.get('id'), 'tag': e.tag.split('}')[-1],
                              'attributes': {k: v for k, v in e.attrib.items() if k in ALLOWED or k == 'style'}}
                             for e in root.iter() if any(k in ALLOWED or k == 'style' for k in e.attrib)]}

def patch(source, plan_path, destination):
    if Path(source).resolve() == Path(destination).resolve():
        raise ValueError('refusing to overwrite original')
    _, root = read(source)
    plan = json.loads(Path(plan_path).read_text(encoding='utf-8'))
    if not isinstance(plan, dict) or not plan:
        raise ValueError('plan must be a nonempty ID-to-attributes object')
    targets = {}
    for e in root.iter():
        if e.get('id'):
            if e.get('id') in targets:
                raise ValueError('duplicate ID: ' + e.get('id'))
            targets[e.get('id')] = e
    for element_id, attrs in plan.items():
        if element_id not in targets:
            raise ValueError('missing ID: ' + element_id)
        if not isinstance(attrs, dict) or not attrs or set(attrs) - ALLOWED:
            raise ValueError('only explicit presentation attributes are accepted')
        e = targets[element_id]
        # Inline CSS overrides XML presentation attributes. Refuse ambiguous mutation.
        styled = {s.split(':', 1)[0].strip() for s in e.get('style', '').split(';') if ':' in s}
        if styled & set(attrs):
            raise ValueError('inline style overrides requested attributes; resolve explicitly')
        for k, v in attrs.items():
            if not isinstance(v, str) or not v or 'url(' in v.lower():
                raise ValueError('attribute values must be nonempty literal strings')
            e.set(k, v)
    Path(destination).parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(destination, encoding='utf-8', xml_declaration=True)
    return inventory(destination)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action', required=True)
    i = sub.add_parser('inventory'); i.add_argument('svg'); i.add_argument('--out')
    q = sub.add_parser('patch'); q.add_argument('svg'); q.add_argument('plan'); q.add_argument('destination')
    args = p.parse_args()
    try:
        result = inventory(args.svg) if args.action == 'inventory' else patch(args.svg, args.plan, args.destination)
        output = json.dumps(result, ensure_ascii=False, indent=2)
        if getattr(args, 'out', None):
            Path(args.out).write_text(output, encoding='utf-8')
        else:
            print(output)
    except (ValueError, OSError, ET.ParseError) as exc:
        p.exit(2, 'error: ' + str(exc) + '\n')

if __name__ == '__main__':
    main()
