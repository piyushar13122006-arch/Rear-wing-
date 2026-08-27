"""
Rear wing AoA sweep driver.

No editing required. Put this file and RunAngle.java in the same folder as
your .sim file, then run it. It asks which .sim to use and which angles to run.

Usage:
    python sweep.py
"""

import subprocess
import shutil
import sys
import time
from pathlib import Path
from datetime import datetime


# The folder this script lives in. Everything is found relative to here,
# so there are no paths to type in.
HERE = Path(__file__).parent.resolve()

TEMPLATE = HERE / "RunAngle.java"
MACRO_DIR = HERE / "macros"
RESULTS = HERE / "sweep_results.csv"

STARCCM_CANDIDATES = [
    "starccm+",
]


def banner(text):
    print()
    print("=" * 64)
    print(f"  {text}")
    print("=" * 64)


def pick_sim_file():
    """List the .sim files in this folder and let the user choose one."""
    sims = sorted(HERE.glob("*.sim"),
                  key=lambda p: p.stat().st_mtime, reverse=True)

    if not sims:
        print(f"No .sim files found in:\n  {HERE}")
        print("\nMove this script into the folder that has your .sim file.")
        sys.exit(1)

    banner("Which .sim file is your validated baseline?")
    print("(most recently modified first)\n")

    for i, s in enumerate(sims, 1):
        when = datetime.fromtimestamp(s.stat().st_mtime).strftime("%d %b %H:%M")
        size = s.stat().st_size / (1024 * 1024)
        print(f"  {i:2d})  {s.name}")
        print(f"        modified {when}   {size:.0f} MB")

    print()
    while True:
        choice = input(f"Enter a number (1-{len(sims)}): ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(sims):
            chosen = sims[int(choice) - 1]
            print(f"\nUsing: {chosen.name}")
            return chosen
        print("Not a valid number - try again.")


def pick_angles():
    """Ask which angles to run, with a sensible default."""
    banner("Which angles do you want to run?")
    print("  Enter angles separated by spaces, e.g.:  -3")
    print("  or a full sweep, e.g.:  -9 -6 -3 0 3 6 9")
    print()
    print("  Just press Enter to run a single test at -3 degrees")
    print()

    raw = input("Angles: ").strip()

    if not raw:
        return [-3.0]

    try:
        return [float(x) for x in raw.replace(",", " ").split()]
    except ValueError:
        print("Couldn't read those as numbers - using -3 only.")
        return [-3.0]


def pick_cores():
    """Ask how many cores, defaulting to 8."""
    raw = input("\nHow many cores? (press Enter for 8): ").strip()
    if not raw:
        return 8
    if raw.isdigit() and int(raw) > 0:
        return int(raw)
    print("Not a valid number - using 8.")
    return 8


def find_starccm():
    """Locate the StarCCM executable, asking the user if we can't."""
    for candidate in STARCCM_CANDIDATES:
        if shutil.which(candidate) or Path(candidate).exists():
            return candidate

    banner("Can't find StarCCM automatically")
    print("You need the full path to the starccm+ executable.")
    print("Typically something like:")
    print(r"  C:\Program Files\Siemens\20.04.008\STAR-CCM+20.04.008\star\bin\starccm+.exe")
    print()
    print("To find it: right-click your StarCCM desktop shortcut,")
    print("choose Properties, and copy the 'Target' box.")
    print()

    while True:
        raw = input("Paste the full path here: ").strip().strip('"')
        if Path(raw).exists():
            return raw
        print("That path doesn't exist - check it and try again.")


def make_macro(angle, template_text):
    """Write a macro for one angle. Returns its path."""
    MACRO_DIR.mkdir(exist_ok=True)

    # keep decimals distinct: -3.5 and -3.0 must not collide
    sign = "m" if angle < 0 else "p"
    mag = f"{abs(angle):g}".replace(".", "p")
    name = f"RunAngle_{sign}{mag}"

    text = template_text.replace("{{ANGLE}}", f"{float(angle)}")
    text = text.replace("public class RunAngle", f"public class {name}")

    path = MACRO_DIR / f"{name}.java"
    path.write_text(text)
    return path


def run_angle(angle, template_text, sim_file, starccm, cores):
    """Launch one batch solve. Returns True on clean exit."""
    macro = make_macro(angle, template_text)

    cmd = [
        starccm,
        "-batch", str(macro),
        "-np", str(cores),
        str(sim_file),
    ]

    banner(f"angle = {angle:+.1f} deg   started {datetime.now():%H:%M:%S}")

    start = time.time()
    result = subprocess.run(cmd, cwd=str(HERE))
    mins = (time.time() - start) / 60

    ok = (result.returncode == 0)
    outcome = "done" if ok else f"FAILED (exit {result.returncode})"
    print(f"\n  {outcome} in {mins:.1f} min")

    return ok


def main():
    banner("Rear wing AoA sweep")
    print(f"Working folder:\n  {HERE}")

    if not TEMPLATE.exists():
        print("\nCan't find RunAngle.java in this folder.")
        print("Download it and put it next to this script.")
        input("\nPress Enter to close.")
        sys.exit(1)

    template_text = TEMPLATE.read_text()

    sim_file = pick_sim_file()
    angles = pick_angles()
    cores = pick_cores()
    starccm = find_starccm()

    # Don't clobber previous results.
    if RESULTS.exists():
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = HERE / f"sweep_results_{stamp}.csv"
        # move, not copy: the macro reuses an existing header, so leaving the
        # old file in place would silently drop any newly added report column
        shutil.move(str(RESULTS), str(backup))
        print(f"\nArchived previous results to {backup.name}")

    banner("Starting")
    print(f"  baseline : {sim_file.name}")
    print(f"  angles   : {angles}")
    print(f"  cores    : {cores}")
    print("\nThe documented 8-core cases averaged about 12.6 min; runtime varies by hardware.")

    failed = []
    sweep_start = time.time()

    for angle in angles:
        if not run_angle(angle, template_text, sim_file, starccm, cores):
            failed.append(angle)

    total = (time.time() - sweep_start) / 60

    banner(f"Sweep finished in {total:.1f} min")

    if failed:
        print(f"  Failed angles: {failed}")
        print("  Look at the StarCCM output above for those cases.")
    else:
        print("  All angles completed.")

    if RESULTS.exists():
        print(f"\n  Results: {RESULTS}")
        print()
        print(RESULTS.read_text())
    else:
        print("\n  No results file was written - check that the report names")
        print("  in RunAngle.java match the reports in your .sim")

    input("\nPress Enter to close.")


if __name__ == "__main__":
    main()
