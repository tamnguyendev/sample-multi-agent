"""Pre-publish check for this repo: no Vietnamese text, no private data, no raw run logs.

Usage (from the repo root):  python -I tools/check_repo.py [--all-files]

By default it checks the files git would commit (tracked + untracked, minus .gitignore'd).
Exit code 0 = clean, 1 = something to fix. Also prints non-ASCII characters and suspicious
identifier tokens for a manual look; those do not fail the check on their own.
"""
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Latin letters with diacritics (Latin-1 Supplement letters, Latin Extended-A/B, Latin Extended Additional).
# Vietnamese text always contains some of these; plain English text should contain none.
DIACRITIC = re.compile(r"[À-ÖØ-öø-ɏḀ-ỿ]")

PRIVATE = [
    (re.compile(r"DESKTOP-[A-Z0-9]+", re.I), "machine name"),
    (re.compile(r"[A-Za-z]:[\\/]+Users[\\/]", re.I), "user profile path"),
    (re.compile(r"\b[D-Z]:[\\/]"), "non-system drive path"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "email address"),
    (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I), "UUID / session id"),
    (re.compile(r"sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|xox[bp]-"), "secret-looking token"),
]
ALLOWED_EMAILS = {"lab@example.invalid"}

# Your own private words (user name, machine name, private project names) go in tools/private_patterns.txt,
# one regular expression per line, matched case-insensitively. That file is in .gitignore: the list of what you
# want to hide must never be published itself.
LOCAL_PATTERNS = ROOT / "tools" / "private_patterns.txt"
if LOCAL_PATTERNS.exists():
    for line in LOCAL_PATTERNS.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            PRIVATE.append((re.compile(line.strip(), re.I), "private word (local list)"))

FORBIDDEN_FILE = re.compile(r"(\.jsonl|\.gitdata|\.console\.txt|\.result\.json|\.out\.txt|\.png|\.jpg)$|(^|/)runs/", re.I)

# Unaccented Vietnamese syllables that should not appear as identifier tokens or file-name parts.
VI_TOKENS = set("""
so chi viec khac tong kiem chay loi ket qua ngay tien danh muc ghi chu nguoi soat thuc bac nhan phien giao xem
nhat phan xu cai dung mau luat sua buoc ngoai dac tham chieu khoi du lieu thuvien chia deu phi dich vu hoa
don luong kho xuat vai lenh tran vong mot hai muoi tram nghin linh cong ep yeu cau uong keo pho nha dem
doi lam viet goc dap moi rieng lap dot hien thay mong duoc khong co cua cho voi trong
""".split()) - {"so", "don", "dung", "pho", "hien", "co"}
TEXT_EXT = {".py", ".md", ".txt", ".json", ".ps1", ".toml", ".html", ".gitignore", ".yml", ".yaml", ""}
CODE_EXT = {".py", ".ps1", ".json", ".html"}


def files(all_files):
    if all_files:
        return sorted(p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.relative_to(ROOT).parts)
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True,
                         text=True, encoding="utf-8", check=True).stdout
    return sorted(ROOT / line for line in out.splitlines() if line.strip())


def tokens(text):
    for ident in re.findall(r"[A-Za-z][A-Za-z0-9_\-]*", text):
        for t in re.split(r"[_\-]|(?<=[a-z])(?=[A-Z])", ident):
            if t:
                yield t.lower()


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # the Windows console default (cp1252) cannot print every character
    all_files = "--all-files" in sys.argv
    bad, review_chars, review_tokens = [], Counter(), Counter()
    for p in files(all_files):
        rel = p.relative_to(ROOT).as_posix()
        if rel == "tools/check_repo.py":
            continue
        if FORBIDDEN_FILE.search(rel):
            bad.append(f"{rel}: raw run output / binary should not be published")
        if DIACRITIC.search(rel):
            bad.append(f"{rel}: accented letter in file name")
        for t in tokens(rel):
            if t in VI_TOKENS:
                review_tokens[f"{t} (path {rel})"] += 1
        if p.suffix.lower() not in TEXT_EXT and p.name != ".gitignore":
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        for n, line in enumerate(text.splitlines(), 1):
            m = DIACRITIC.search(line)
            if m:
                bad.append(f"{rel}:{n}: accented letter {m.group()!r}: {line.strip()[:100]}")
            for rx, why in PRIVATE:
                for m in rx.finditer(line):
                    if why == "email address" and m.group() in ALLOWED_EMAILS:
                        continue
                    bad.append(f"{rel}:{n}: {why} {m.group()!r}")
            for ch in line:
                if ord(ch) > 127 and not DIACRITIC.match(ch):
                    review_chars[ch] += 1
        if p.suffix.lower() in CODE_EXT:
            for t in tokens(text):
                if t in VI_TOKENS:
                    review_tokens[f"{t} ({rel})"] += 1
    for b in bad:
        print("FAIL", b)
    if review_chars:
        print("non-ASCII characters (review):", " ".join(f"{c!r}x{k}" for c, k in review_chars.most_common()))
    if review_tokens:
        print("possible Vietnamese tokens (review):")
        for t, k in review_tokens.most_common():
            print(f"  {t} x{k}")
    print(f"checked {len(files(all_files))} files: {'CLEAN' if not bad else f'{len(bad)} problem(s)'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
