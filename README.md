# ves-rate-cli

A command-line tool that shows the current USD to VES exchange rate (official BCV or parallel) and converts amounts in either direction.

## Features

- Official BCV rate and parallel rate (`--paralelo`)
- Converts USD to VES, or VES to USD (`--ves`)
- Several amounts in one command
- Numbers formatted according to your system locale
- Shows when the rate was last updated, with a warning if the data is stale

## Installation

```bash
git clone git@github.com:jmr0701/ves-rate-cli.git
cd ves-rate-cli
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Tested on Python 3.12.

## Usage

```bash
python rate.py                 # rate and conversion of 1 USD
python rate.py 10 100          # convert 10 and 100 USD to VES
python rate.py 10 --paralelo   # use the parallel rate
python rate.py 5000 --ves      # convert 5000 VES to USD
python rate.py -h              # show all options
```

Example output:

```
Official BCV rate: 940,77 Bs per USD (updated on 12/18/2026)

10,00 USD = 9.407,70 Bs
100,00 USD = 94.077,04 Bs

```

## Options

| Option | Description |
|---|---|
| `amounts` | One or more amounts to convert (default: 1) |
| `-p`, `--paralelo`, `--parallel`,  | Use the parallel rate instead of the official BCV rate |
| `--ves` | Treat the amounts as VES and convert them to USD |

## Data source

Rates come from [DolarApi](https://github.com/enzonotario/dolarapi.com), with [chitty-bcv-api](https://github.com/chitty400/chitty-bcv-api) as a fallback if DolarApi is unavailable. Both are free community APIs, not official services, so availability and accuracy are not guaranteed. Always check the official BCV website for anything important.

The parallel rate from the fallback is calculated by chitty-bcv-api from Binance P2P ads using its own formula, so it may differ from DolarApi's value. The program prints a warning when it uses the fallback.

## License

MIT
