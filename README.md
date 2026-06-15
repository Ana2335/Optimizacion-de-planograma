# Shelf Space Optimization Using Artificial Bee Colony (ABC)

## Description

This project implements a shelf-space optimization model for retail environments using the Artificial Bee Colony (ABC) metaheuristic.

The objective is to maximize the expected visibility and placement performance of products while respecting physical shelf constraints, product dimensions, and merchandising rules.

The system generates optimized planograms, validates space usage, performs sensitivity analysis, and produces visual representations of the final layout.

## Features

- Product allocation across multiple shelves.
- Capacity constraint validation.
- Visibility-based placement strategy.
- Artificial Bee Colony optimization algorithm.
- Monte Carlo demand simulation.
- Planogram generation.
- Sensitivity analysis.
- Multiple-run evaluation for expected product locations.
- Automatic PDF visualization of shelf layouts.
- Performance metrics and execution time reporting.

## Methodology

The optimization process follows these stages:

1. Data loading and preprocessing.
2. Product and shelf parameter extraction.
3. Initial solution generation.
4. Artificial Bee Colony optimization.
5. Monte Carlo simulation for demand estimation.
6. Planogram construction.
7. Layout validation.
8. Sensitivity analysis.
9. Visualization and reporting.

## Optimization Model

### Objective

Maximize the expected merchandising performance of products considering:

- Number of allocated facings.
- Product demand estimates.
- Shelf visibility factors.

### Constraints

- Shelf capacity limits.
- Product facing requirements.
- Product placement restrictions.
- Physical spacing between products.
- Category-specific positioning rules.

## Technologies Used

- Python 3
- NumPy
- Pandas
- Matplotlib
- OpenPyXL

## Project Structure

project/
│
├── Bases de datos/
│   ├── products.csv
│   ├── shelves.xlsx
│   └── example_planogram.csv
│
├── Resultados/
│   ├── planogram.csv
│   ├── summary_runs.csv
│   ├── sensitivity_analysis.csv
│   ├── execution_times.csv
│   └── planogram_visualization.pdf
│
└── main.py

## Outputs

The program generates:

- planogram.csv → Optimized product allocation.
- summary_runs.csv → Results from multiple optimization runs.
- expected_locations.csv → Expected product locations.
- sensitivity_analysis.csv → Sensitivity analysis results.
- execution_times.csv → Computational performance metrics.
- planogram_visualization.pdf → Visual representation of shelf layouts.

## Example Applications

This methodology can be adapted to:

- Retail shelf planning.
- Warehouse slotting.
- Inventory presentation optimization.
- Merchandising analysis.
- Product visibility studies.

## Disclaimer

This repository contains an academic implementation developed for educational and research purposes. The datasets used are not included and may need to be replaced with equivalent data structures before execution.

## Authors

- Ana Lidia Arteaga Bretón
- Axel Gabriel Rocha Pérez
- Ian Roberto Rendón Berlanga
- Daniel Garnelo Martínez
- Ricardo Ballesteros Amavizca
