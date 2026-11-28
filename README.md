# Intelligent Courier Planning System

**Name:** Navya Kumar  
**Roll No:** 2501410054  
**Course:** B.Tech CSE – Cyber Security

Given parcels and a road network, this Python program prioritises the parcels,
picks the best set for one trip, finds shortest paths, builds a delivery route
and produces a loading plan. It also benchmarks the algorithms involved.

![Route map for the small dataset](outputs/small/route_map.png)

## Requirements
- Python 3.9 or newer
- The planner and tests use only the standard library
- `matplotlib` for maps and charts, `reportlab` to rebuild the PDF report

## Execution steps
```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m courier demo                                   # all three datasets
python -m courier plan --data data/small --capacity 15 --out outputs/small
python -m courier path D J                               # one shortest path
python -m unittest -v                                    # tests
python benchmarks/benchmark.py                           # runtime CSVs and charts
python scripts/capture_outputs.py                        # output images
python scripts/make_report.py --name "Navya Kumar" --roll "2501410054"
```
Run all commands from the project folder. On some systems use `python3`.

### `plan` options
| Option | Default | Meaning |
|---|---|---|
| `--data` | `data/small` | folder with `parcels.csv` and `graph.json` |
| `--capacity` | 15 | vehicle capacity, kg |
| `--speed` | 25 | km/h |
| `--service` | 3 | minutes per stop |
| `--mode` | `deadline` | `deadline` or `distance` |
| `--out` | `outputs/run` | where results are saved |
| `--all` | off | print every row |
| `--no-charts` | off | skip PNG files |

`deadline` mode searches for fewer late parcels first, then less weighted
lateness, then shorter distance. It runs for up to 60 stops.

## Project layout
```
courier/        models, sorting, knapsack, graph, routing, schedule,
                planner (pipeline), report, visualize, cli
data/           small, medium, large sample datasets
tests/          unit tests
benchmarks/     benchmark.py
scripts/        data generator, output capture, report builder
outputs/        results, maps, benchmark CSVs and charts
docs/           DESIGN.md, DEMO.md, Final_Report.pdf, screenshots/
```

## Sample datasets
| Name | Nodes | Roads | Parcels | Demo capacity |
|---|---|---|---|---|
| small | 10 | 19 | 12 | 15 kg |
| medium | 40 | 86 | 50 | 40 kg |
| large | 200 | 422 | 250 | 100 kg |

All data is synthetic. `python scripts/generate_data.py` recreates it.

## Where each assignment phase is covered
| Phase | Code | Evidence |
|---|---|---|
| 1 Design | `courier/models.py` | `docs/DESIGN.md` |
| 2 Prioritisation and box filling | `sorting.py`, `knapsack.py` | screenshots 01-03, 06; `outputs/*/dp_table.csv` |
| 3 Routes and graphs | `graph.py`, `routing.py`, `schedule.py` | screenshots 04, 05, 07; route maps |
| 4 Performance and testing | `tests/`, `benchmarks/` | `outputs/benchmarks/`, screenshot 08 |
| 5 Report and demonstration | `scripts/` | `docs/Final_Report.pdf`, `docs/DEMO.md` |

## Limitations
- Plans one trip; the remaining parcels are listed as deferred.
- Urgent parcels get a high score but are not guaranteed a place.
- Weight is the only capacity limit; the packing plan is a loading order, not a 3-D layout.
- Constant travel speed, no traffic.
- Routes for more than 12 stops are heuristic.

## Uploading to GitHub
Create an empty repository on GitHub, then:
```bash
git init
git add .
git commit -m "Intelligent courier planning system"
git branch -M main
git remote add origin https://github.com/<username>/<repository>.git
git push -u origin main
```
