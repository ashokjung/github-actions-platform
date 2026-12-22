import subprocess


def run(expression: str) -> object:
    subprocess.run("ls", shell=True, check=False)
    return eval(expression)
