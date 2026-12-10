"""命令行入口共用的终端编码设置。"""

import sys


def use_utf8_output() -> None:
    """把 stdout/stderr 切成 UTF-8，写不出的字符换成 ?。

    Windows 上输出被管道接走时，Python 默认用系统代码页（中文系统是 GBK）：
    遇到 ↳、⏳、emoji 这类代码页里没有的字符会抛 UnicodeEncodeError，
    其余中文则按 GBK 写出，按 UTF-8 读取的宿主会看到乱码。
    要在解析参数之前调用，--help 和参数报错也从这里输出。
    """
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def read_stdin_utf8() -> str:
    """把 stdin 按 UTF-8 读完，去掉开头的 BOM。

    不是 UTF-8 时抛 UnicodeDecodeError：这里读到的内容会写进记忆库，不能悄悄换成替代字符。
    """
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8-sig", errors="strict")
    return sys.stdin.read()
