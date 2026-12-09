"""Standalone figures from measured run summaries, using the Agg backend."""

def comparison_chart(result, output):
    import os
    import tempfile
    from pathlib import Path
    os.environ.setdefault('MPLCONFIGDIR', str(Path(tempfile.gettempdir()) / 'swarmrescue-matplotlib'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    policies = list(result['summary'])
    names = ['Independent', 'Centralized', 'Fixed CNP', 'Adaptive CNP']
    panels = [('coverage', 'Final accessible coverage (%)'),
              ('restricted_completion_ticks', 'Completion ticks (incomplete = limit)'),
              ('messages', 'Logical messages sent'),
              ('communication_bytes', 'Serialized message volume (bytes)'),
              ('duplicate_exploration', 'Duplicate agent-cell observations'),
              ('restricted_recovery_delay', 'Failure task-resolution ticks (unresolved = limit)')]
    fig, axes = plt.subplots(2, 3, figsize=(15, 8), constrained_layout=True)
    for ax, (metric, title) in zip(axes.flat, panels):
        stats = [result['summary'][p]['metrics'][metric] for p in policies]
        values = [s['mean'] if s['mean'] is not None else 0 for s in stats]
        # Asymmetric percentile bootstrap intervals need not contain the observed
        # mean for skewed tiny samples, so render their endpoints independently.
        ax.bar(range(4), values, color=['#7187a1', '#c69654', '#429b89', '#8673b7'])
        for i, stat in enumerate(stats):
            if stat['mean_ci95']:
                lo, hi = stat['mean_ci95']
                ax.vlines(i, lo, hi, color='black', linewidth=1.5)
                ax.hlines([lo, hi], i-.08, i+.08, color='black')
            if stat['n'] == 0:
                ax.text(i, 0, 'N/A', ha='center', va='bottom')
        ax.set_xticks(range(4), names, rotation=15, ha='right')
        ax.set_title(title, fontsize=10)
        ax.set_ylim(bottom=0)
        ax.spines[['top', 'right']].set_visible(False)
        ax.grid(axis='y', alpha=.2)
        ax.set_axisbelow(True)
    fig.suptitle('SwarmRescue paired scenarios — measured outcomes and seed bootstrap 95% intervals')
    fig.savefig(output / 'comparison.png', dpi=170)
    fig.savefig(output / 'comparison.svg')
    plt.close(fig)
