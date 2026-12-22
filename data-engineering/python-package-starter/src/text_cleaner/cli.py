import argparse

from . import normalize


def main():
    parser = argparse.ArgumentParser(description="Normalize one input string")
    parser.add_argument("text")
    parser.add_argument("--casefold", action="store_true")
    args = parser.parse_args()
    print(normalize(args.text, casefold=args.casefold))


if __name__ == "__main__":
    main()
