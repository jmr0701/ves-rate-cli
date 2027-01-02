# ves-rate-cli

![CI](https://github.com/jmr0701/ves-rate-cli/actions/workflows/ci.yml/badge.svg)

A command-line tool that shows the current USD/EUR to VES exchange rate (official BCV or parallel) and converts amounts in either direction.

## Features

- Official BCV rate and parallel rate (`--paralelo`)
- Converts USD to VES, or VES to USD (`--ves`)
- Converts EUR to VES, or VES to EUR (`--eur`)
- Several amounts in one command
- Numbers formatted according to your system locale
- Shows when the rate was last updated, with a warning if the data is stale
- Falls back to a second data source if the primary data source is unavailable or returns invalid data

## Installation

Requires Python 3.10 or newer.

### As a command (recommended)

[pipx](https://pipx.pypa.io) installs the tool in its own environment and adds the `ves-rate` command, which works from any folder:

```bash
git clone https://github.com/jmr0701/ves-rate-cli.git
cd ves-rate-cli
pipx install .
ves-rate 10 --eur
```

### From source

```bash
git clone https://github.com/jmr0701/ves-rate-cli.git
cd ves-rate-cli
python3 -m venv venv
source venv/bin/activate
pip install .
python rate.py 10 --eur
```

## Usage

If you installed with pipx, use `ves-rate` in place of `python rate.py`.

```bash
python rate.py                  # rate and conversion of 1 USD
python rate.py --eur            # rate and conversion of 1 EUR
python rate.py 10 100           # convert 10 and 100 USD to VES
python rate.py 10 --paralelo    # use the parallel rate
python rate.py 10 --eur         # convert 10 EUR to VES
python rate.py 5000 --ves       # convert 5000 VES to USD
python rate.py 5000 --ves --eur # convert 5000 VES to EUR
python rate.py -h               # show all options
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
| `amounts` | One or more positive amounts to convert (default: 1) |
| `-p`, `--paralelo`, `--parallel`  | Use the parallel rate instead of the official BCV rate |
| `--ves` | Treat the amounts as VES and convert them to USD/EUR |
| `--eur`, `--euros` | Use euros instead of US dollars |

## Caching

The CLI caches rates locally for 60 minutes to reduce unnecessary API requests. The cache is stored at `~/.cache/ves-rate-cli/rates.json` in your home directory.

For each currency and rate type, the CLI uses this order:

1. Use a fresh cached DolarApi rate, if available.
2. Otherwise, try DolarApi.
3. If DolarApi fails, use a fresh cached Chitty BCV/P2P rate, if available.
4. If there is no fresh Chitty cache entry, request the Chitty API.

Cached fallback rates are identified in the CLI warning. Cache entries older than 60 minutes are treated as expired and refreshed when needed. If the cache cannot be read or written, the CLI continues by attempting to fetch the rate from the APIs.

If both sources fail, the most recent cached rate is shown with a warning, even if that cache is stale.

## Running tests

```bash
pip install -e ".[dev]"
pytest
```

## Data source

Rates come from [DolarApi](https://github.com/enzonotario/dolarapi.com), with [chitty-bcv-api](https://github.com/chitty400/chitty-bcv-api) as a fallback if DolarApi is unavailable. Both are free community APIs, not official services, so availability and accuracy are not guaranteed. Always check the official BCV website for anything important.

The parallel rate from the fallback is calculated by chitty-bcv-api from Binance P2P ads using its own formula, so it may differ from DolarApi's value. The program prints a warning when it uses the fallback.

## License

MIT
