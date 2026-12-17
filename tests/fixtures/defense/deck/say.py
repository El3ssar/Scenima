"""What a build prints: lines that stay, and (in a terminal) one line of progress that is written over."""
import sys


def progress(words=""):
    if sys.stdout.isatty():
        print(f"\r\033[K{words}", end="", flush=True)


def say(words):
    progress()
    print(words, flush=True)
