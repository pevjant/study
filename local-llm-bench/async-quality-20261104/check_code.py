"""Run only a restricted, IO-free Python subset in a bounded child process."""
import ast
import builtins
import copy
import json
from pathlib import Path
import resource
import sys

METHODS = {'append','pop','get','keys','values','items','remove','sort','add','discard','copy'}
BUILTINS = {n:getattr(builtins,n) for n in ('len','range','enumerate','sorted','min','max','sum','abs','list','dict','set','tuple','zip','reversed','int','str','bool','isinstance','ValueError')}
NODES = set('Module FunctionDef arguments arg Return Assign AugAssign AnnAssign Expr Constant Name Load Store List Tuple Dict Set Subscript Slice Attribute Call keyword For While If IfExp Compare BoolOp BinOp UnaryOp And Or Not Add Sub Mult Div FloorDiv Mod Pow UAdd USub Eq NotEq Lt LtE Gt GtE In NotIn Is IsNot Break Continue Pass ListComp SetComp DictComp GeneratorExp comprehension Lambda Delete Del Raise'.split())


def clean(text):
    text = text.strip()
    if text.startswith('```') and text.endswith('```'):
        text = '\n'.join(text.splitlines()[1:-1])
    return text


def validate(source):
    tree = ast.parse(source)
    functions = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    if len(tree.body) != 1 or len(functions) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        raise ValueError('Exactly one function required')
    function = functions[0]
    if function.name != 'solve' or function.decorator_list or function.args.defaults or function.args.kw_defaults:
        raise ValueError('Unexpected function contract')
    for node in ast.walk(tree):
        if type(node).__name__ not in NODES:
            raise ValueError('Forbidden syntax: '+type(node).__name__)
        if isinstance(node, ast.Name) and node.id.startswith('_') and node.id != '_':
            raise ValueError('Private names forbidden')
        if isinstance(node, ast.Attribute) and node.attr not in METHODS:
            raise ValueError('Forbidden attribute: '+node.attr)
        if isinstance(node, ast.Call):
            target = node.func
            if not (isinstance(target, ast.Name) and target.id in {*BUILTINS, 'solve'} or isinstance(target, ast.Attribute) and target.attr in METHODS):
                raise ValueError('Forbidden call')
    return tree


def check(source, tests, immutable=False):
    tree = validate(clean(source))
    scope = {'__builtins__':BUILTINS}
    exec(compile(tree, '<model-generated-restricted>', 'exec'), scope)
    failures = []
    for i, (value, expected) in enumerate(tests):
        argument = copy.deepcopy(value)
        try:
            actual = scope['solve'](argument)
            if actual != expected or immutable and argument != value:
                failures.append({'test':i,'expected':expected,'actual':actual,'mutated':argument != value})
        except Exception as exc:
            failures.append({'test':i,'error':repr(exc)})
    return {'tests':len(tests),'passed':len(tests)-len(failures),'failures':failures}


if __name__ == '__main__':
    resource.setrlimit(resource.RLIMIT_CPU, (3,3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0,0))
    payload = json.load(sys.stdin)
    try:
        print(json.dumps(check(**payload)))
    except Exception as exc:
        print(json.dumps({'blocked_or_error':repr(exc)}))
        sys.exit(2)
