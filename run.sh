#!/usr/bin/env bash
# Starts the lab on this computer. The first start installs PySpark and Delta Lake in .venv.
set -e
cd "$(dirname "$0")"
export PORT="${PORT:-8050}"

# Java 17 or 21
java_ok() { [ -x "$1/bin/java" ] && "$1/bin/java" -version 2>&1 | grep -Eq 'version "(17|21)[."]'; }
found=""
for home in "$JAVA_HOME" \
            "$(/usr/libexec/java_home -v 17 2>/dev/null)" "$(/usr/libexec/java_home -v 21 2>/dev/null)" \
            /opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home /opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home \
            /usr/local/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home /usr/local/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home \
            "$(dirname "$(dirname "$(readlink -f "$(command -v java)" 2>/dev/null)")" 2>/dev/null)" /usr/lib/jvm/*; do
  if [ -n "$home" ] && java_ok "$home"; then found="$home"; break; fi
done
if [ -z "$found" ]; then
  echo "Spark needs Java 17 or 21. On a Mac: brew install openjdk@17"; exit 1
fi
export JAVA_HOME="$found"

# Python 3.10 to 3.13
if [ ! -x .venv/bin/python ]; then
  py=""
  for p in python3.12 python3.11 python3.13 python3.10 python3; do
    if command -v $p >/dev/null && $p -c 'import sys; sys.exit(not (3,10) <= sys.version_info[:2] <= (3,13))' 2>/dev/null; then py=$p; break; fi
  done
  if [ -z "$py" ]; then echo "PySpark 4.0 needs Python 3.10 to 3.13. On a Mac: brew install python@3.12"; exit 1; fi
  echo "Making .venv with $($py --version)"
  $py -m venv .venv
fi
if ! cmp -s requirements.txt .venv/installed.txt; then
  echo "Installing PySpark, Delta Lake, and Flask. This takes a few minutes, once."
  .venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt
  cp requirements.txt .venv/installed.txt
fi
unset SPARK_HOME PYSPARK_SUBMIT_ARGS          # another Spark on this computer must not get in the way
exec .venv/bin/python app.py
