"""The list of driving-style metrics the program can compare.

Each metric is a dictionary with a label, a measure function, a score function
and a plot function. See the top of compare_style.py for what each one does.

To add another metric:
  1. Write its measure, score and plot functions in its own file.
  2. Import them below and add an entry to METRICS.
main.py picks it up automatically.
"""
from f1.braking_style import measure_braking, add_aggression_score
from f1.steering_style import measure_steering, add_steering_score
from f1.plots import plot_comparison, plot_steering

METRICS = {
    "braking": {
        "label": "braking style (aggressive vs smooth)",
        "measure": measure_braking,
        "score": add_aggression_score,
        "plot": plot_comparison,
    },
    "steering": {
        "label": "steering style (gentle vs hard cornering)",
        "measure": measure_steering,
        "score": add_steering_score,
        "plot": plot_steering,
    },
}
