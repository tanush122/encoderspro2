import ast
src = open(r'e:\\caiencoder\src\cai\util.py', encoding='utf-8').read()
lines = src.split('\n')
funcs = [
    'update_agent_streaming_content',
    'finish_agent_streaming',
    'start_tool_streaming',
    'update_tool_streaming',
    'finish_tool_streaming',
    'cli_print_tool_output'
]
class V(ast.NodeVisitor):
    def visit_FunctionDef(self, n):
        if n.name in funcs:
            print(f'-- {n.name} at {n.lineno}')
            # print up to the colon
            func_def_lines = []
            for i in range(n.lineno-1, len(lines)):
                func_def_lines.append(lines[i])
                if ':' in lines[i]:
                    break
            print('\n'.join(func_def_lines))
        self.generic_visit(n)
V().visit(ast.parse(src))
