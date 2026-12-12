"""Check real result files. Optional exact JSON Schema; no invented case schema."""
import argparse
import json
from pathlib import Path

def pointer(document, path):
    if not path.startswith('/'):
        raise ValueError('JSON Pointer must start with /')
    for raw in path[1:].split('/'):
        key = raw.replace('~1', '/').replace('~0', '~')
        document = document[int(key)] if isinstance(document, list) else document[key]
    return document

def check(result_path, case_id, pointers, schema=None):
    result_path = Path(result_path)
    result = json.loads(result_path.read_text(encoding='utf-8'))
    if not isinstance(result, dict) or result.get('case_id') != case_id:
        raise ValueError('result must be object with exact case_id')
    if schema is not None:
        import jsonschema
        validator = jsonschema.validators.validator_for(schema)
        validator.check_schema(schema)
        validator(schema).validate(result)
    checked = []
    for ptr in pointers:
        name = pointer(result, ptr)
        if not isinstance(name, str) or not name.strip():
            raise ValueError('file reference must be a nonempty string: ' + ptr)
        file = Path(name)
        if not file.is_absolute():
            file = result_path.parent / file
        if not file.is_file() or file.stat().st_size == 0:
            raise ValueError('missing/empty file: ' + str(file))
        checked.append({'pointer': ptr, 'path': str(file), 'bytes': file.stat().st_size})
    return {'case_id': case_id, 'schema_checked': schema is not None, 'files_checked': checked,
            'limitations': 'Does not infer contract, inspect pixels, or verify scientific meaning.'}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('result'); p.add_argument('--case-id', required=True)
    p.add_argument('--path-pointer', action='append', default=[])
    p.add_argument('--schema', help='Exact JSON Schema extracted from actual output_contract, if applicable')
    a = p.parse_args()
    try:
        schema = json.loads(Path(a.schema).read_text(encoding='utf-8')) if a.schema else None
        print(json.dumps(check(a.result, a.case_id, a.path_pointer, schema), ensure_ascii=False, indent=2))
    except Exception as exc:
        p.exit(2, 'error: ' + str(exc) + '\n')

if __name__ == '__main__':
    main()
