import ast
file_path = r'e:\caiencoder\src\cai\util.py'
with open(file_path, 'r', encoding='utf-8') as f:
    src = f.read()

class V(ast.NodeVisitor):
    def visit_FunctionDef(self, node):
        for n in ast.walk(node):
            if isinstance(n, ast.Call) and getattr(n.func, 'id', '') == 'print':
                print(f"Function \033[36m{node.name}\033[0m uses print() at line \033[33m{n.lineno}\033[0m")
        self.generic_visit(node)

V().visit(ast.parse(src))
