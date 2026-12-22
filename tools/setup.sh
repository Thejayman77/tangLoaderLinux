#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
mkdir -p .work
cd .work
checkout() {
    if [[ ! -d "$1" ]]; then
        git init -q "$1"
        git -C "$1" fetch -q --depth 1 "https://github.com/$2.git" "$3"
        git -C "$1" checkout -q --detach FETCH_HEAD
    fi
    [[ $(git -C "$1" rev-parse HEAD) == "$3" ]] || exit 1
}
checkout cpu litex-hub/pythondata-cpu-vexriscv-smp 0b753ec77b18da33a056ff77c5b100309cfe6b59
checkout litex enjoy-digital/litex 4d39044c2398ce36c4dda8f281cfe66615d8fe0a
checkout litex-boards litex-hub/litex-boards 1a13586e8e176ef6edc3e1830a2f31e0e764a0b1
checkout litedram enjoy-digital/litedram 17c5b519091b4b13e53b3df00c9be17f70139ecd
checkout linux-on-litex-vexriscv litex-hub/linux-on-litex-vexriscv 25a4a0296629d0ee7fcd2ebae287013d3ae245d8
[[ -d env ]] || uv venv --python 3.11 env
source env/bin/activate
uv pip install -r ../tools/requirements.txt -e cpu -e litex -e litex-boards -e litedram
for file in Image opensbi.bin.tangnano20k sipeed_tang_nano_20k.dtb; do
    [[ -f "$file" ]] || curl -fsSL "https://raw.githubusercontent.com/sipeed/TangNano-20K-example/e23949a0a77381b94960cbc4e97a7c5e5ba8d222/linux/image/$file" -o "$file"
done
shasum -a 256 -c ../tools/reference.sha256
