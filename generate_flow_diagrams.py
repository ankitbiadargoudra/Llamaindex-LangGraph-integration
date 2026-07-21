"""
Generate data flow diagrams as PNG images for architect review.
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

# Set style
plt.style.use('default')
colors = {
    'orchestration': '#dbeafe',
    'orchestration_border': '#3b82f6',
    'data': '#f3e8ff',
    'data_border': '#a855f7',
    'rag': '#dcfce7',
    'rag_border': '#22c55e',
    'sql': '#bfdbfe',
    'sql_border': '#0284c7',
    'checkpoint': '#fef3c7',
    'checkpoint_border': '#f59e0b',
    'text_dark': '#1f2937',
    'text_light': '#6b7280',
}

def create_arrow(ax, x1, y1, x2, y2, color='#3b82f6', width=2):
    """Create an arrow between two points."""
    arrow = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle='->', mutation_scale=25, linewidth=width,
        color=color, zorder=1
    )
    ax.add_patch(arrow)

def create_box(ax, x, y, width, height, text, bg_color, border_color, text_color='#1f2937'):
    """Create a box with text."""
    box = FancyBboxPatch(
        (x - width/2, y - height/2), width, height,
        boxstyle="round,pad=0.1", edgecolor=border_color, facecolor=bg_color,
        linewidth=2, zorder=2
    )
    ax.add_patch(box)
    ax.text(x, y, text, ha='center', va='center', fontsize=10, fontweight='bold',
            color=text_color, zorder=3, wrap=True)

# ============================================================================
# DIAGRAM 1: LangGraph Flow
# ============================================================================

fig, ax = plt.subplots(figsize=(14, 10), facecolor='white')
ax.set_xlim(0, 14)
ax.set_ylim(0, 10)
ax.axis('off')

# Title
ax.text(7, 9.5, 'LangGraph Orchestration Flow (Current)',
        ha='center', fontsize=16, fontweight='bold', color=colors['text_dark'])
ax.text(7, 9, 'State Graph with MemorySaver Checkpointer',
        ha='center', fontsize=11, color=colors['text_light'])

# User Input
create_box(ax, 7, 7.8, 3, 0.6, 'User Input Query',
           colors['orchestration'], colors['orchestration_border'])

# Classifier Node
create_arrow(ax, 7, 7.5, 7, 6.9)
create_box(ax, 7, 6.5, 3, 0.6, 'Intent Classifier Node',
           colors['orchestration'], colors['orchestration_border'])

# Routing
create_arrow(ax, 7, 6.2, 7, 5.6)
ax.text(7, 5.4, 'Conditional Edge Router', ha='center', fontsize=9,
        color=colors['text_light'], style='italic')

# RAG Node
create_arrow(ax, 6.2, 5.3, 4, 4.7)
create_box(ax, 3, 4.3, 3, 0.8, 'RAG Node\n(RetrievalPipeline)',
           colors['rag'], colors['rag_border'])

# SQL Node
create_arrow(ax, 7.8, 5.3, 10, 4.7)
create_box(ax, 11, 4.3, 3, 0.8, 'SQL Node\n(FunctionAgent)',
           colors['sql'], colors['sql_border'])

# Converge
create_arrow(ax, 3, 3.9, 7, 3.4, color=colors['orchestration_border'])
create_arrow(ax, 11, 3.9, 7, 3.4, color=colors['orchestration_border'])

# Output
create_box(ax, 7, 2.8, 3, 0.6, 'User Response (Output)',
           colors['orchestration'], colors['orchestration_border'])

# Checkpoint indicator (left)
checkpoint_box = FancyBboxPatch(
    (0.3, 3.2), 2, 4.5, boxstyle="round,pad=0.1",
    edgecolor=colors['checkpoint_border'], facecolor=colors['checkpoint'],
    linewidth=2, linestyle='--', zorder=0
)
ax.add_patch(checkpoint_box)

ax.text(1.3, 7.3, 'MemorySaver', ha='center', fontsize=9, fontweight='bold',
        color='#92400e')
ax.text(1.3, 7, 'Checkpoints', ha='center', fontsize=8, color='#92400e')

# Checkpoint dots
for y, label in [(6.3, 'After classifier'), (4.8, 'Before action'), (3.3, 'After response')]:
    ax.plot(1.3, y, 'o', color=colors['checkpoint_border'], markersize=6, zorder=3)
    ax.text(1.8, y, label, fontsize=7, color='#92400e', va='center')

# Legend
legend_elements = [
    mpatches.Patch(facecolor=colors['orchestration'], edgecolor=colors['orchestration_border'], label='Orchestration (LangGraph)'),
    mpatches.Patch(facecolor=colors['rag'], edgecolor=colors['rag_border'], label='RAG (LlamaIndex)'),
    mpatches.Patch(facecolor=colors['sql'], edgecolor=colors['sql_border'], label='SQL (LlamaIndex)'),
    mpatches.Patch(facecolor=colors['checkpoint'], edgecolor=colors['checkpoint_border'], label='Checkpointing (Automatic)'),
]
ax.legend(handles=legend_elements, loc='lower center', ncol=2, fontsize=9, frameon=True)

plt.tight_layout()
plt.savefig('C:\\Users\\ankit.m.b\\OneDrive - InTimeTec Visionsoft Pvt. Ltd.,\\Documents\\Projects\\MICRON\\diagrams\\1_langgraph_flow.png',
            dpi=300, bbox_inches='tight', facecolor='white')
print("✓ Created: 1_langgraph_flow.png")
plt.close()

# ============================================================================
# DIAGRAM 2: LlamaIndex Flow
# ============================================================================

fig, ax = plt.subplots(figsize=(14, 10), facecolor='white')
ax.set_xlim(0, 14)
ax.set_ylim(0, 10)
ax.axis('off')

# Title
ax.text(7, 9.5, 'LlamaIndex Workflow Event Flow (Proposed)',
        ha='center', fontsize=16, fontweight='bold', color=colors['text_dark'])
ax.text(7, 9, 'Event-based Orchestration with Manual DualLayerMemory',
        ha='center', fontsize=11, color=colors['text_light'])

# User Input
create_box(ax, 7, 7.8, 3, 0.6, 'User Input Query',
           colors['orchestration'], colors['orchestration_border'])

# Classify Step
create_arrow(ax, 7, 7.5, 7, 6.9)
create_box(ax, 7, 6.5, 3, 0.7, '@step: Classify\n(Returns Event Union)',
           colors['data'], colors['data_border'], text_color='#6b21a8')

# Routing
create_arrow(ax, 7, 6.15, 7, 5.6)
ax.text(7, 5.4, 'Event Type Routing', ha='center', fontsize=9,
        color=colors['text_light'], style='italic')

# RAG Event
create_arrow(ax, 6.2, 5.3, 4, 4.7)
create_box(ax, 3, 4.3, 3, 0.8, '@step: Handle RAG\n(RetrievalPipeline)',
           colors['rag'], colors['rag_border'])

# SQL Event
create_arrow(ax, 7.8, 5.3, 10, 4.7)
create_box(ax, 11, 4.3, 3, 0.8, '@step: Handle SQL\n(FunctionAgent)',
           colors['sql'], colors['sql_border'])

# Converge
create_arrow(ax, 3, 3.9, 7, 3.4, color=colors['data_border'])
create_arrow(ax, 11, 3.9, 7, 3.4, color=colors['data_border'])

# Output
create_box(ax, 7, 2.8, 3, 0.6, 'User Response (Output)',
           colors['orchestration'], colors['orchestration_border'])

# Manual checkpoint indicator (left)
checkpoint_box = FancyBboxPatch(
    (0.3, 3.2), 2, 4.5, boxstyle="round,pad=0.1",
    edgecolor=colors['checkpoint_border'], facecolor=colors['checkpoint'],
    linewidth=2, linestyle='--', zorder=0
)
ax.add_patch(checkpoint_box)

ax.text(1.3, 7.3, 'Manual Memory', ha='center', fontsize=9, fontweight='bold',
        color='#92400e')
ax.text(1.3, 7, 'DualLayerMemory', ha='center', fontsize=8, color='#92400e')

# Checkpoint dots
for y, label in [(6.3, 'Load history'), (4.8, 'Process step'), (3.3, 'Save response')]:
    ax.plot(1.3, y, 'o', color=colors['checkpoint_border'], markersize=6, zorder=3)
    ax.text(1.8, y, label, fontsize=7, color='#92400e', va='center')

# Legend
legend_elements = [
    mpatches.Patch(facecolor=colors['data'], edgecolor=colors['data_border'], label='Workflow Events (LlamaIndex)'),
    mpatches.Patch(facecolor=colors['rag'], edgecolor=colors['rag_border'], label='RAG (LlamaIndex)'),
    mpatches.Patch(facecolor=colors['sql'], edgecolor=colors['sql_border'], label='SQL (LlamaIndex)'),
    mpatches.Patch(facecolor=colors['checkpoint'], edgecolor=colors['checkpoint_border'], label='Checkpointing (Manual)'),
]
ax.legend(handles=legend_elements, loc='lower center', ncol=2, fontsize=9, frameon=True)

plt.tight_layout()
plt.savefig('C:\\Users\\ankit.m.b\\OneDrive - InTimeTec Visionsoft Pvt. Ltd.,\\Documents\\Projects\\MICRON\\diagrams\\2_llamaindex_flow.png',
            dpi=300, bbox_inches='tight', facecolor='white')
print("✓ Created: 2_llamaindex_flow.png")
plt.close()

# ============================================================================
# DIAGRAM 3: Complete Data Flow Comparison
# ============================================================================

fig, ax = plt.subplots(figsize=(16, 12), facecolor='white')
ax.set_xlim(0, 16)
ax.set_ylim(0, 12)
ax.axis('off')

# Title
ax.text(8, 11.5, 'Complete End-to-End Data Flow Comparison',
        ha='center', fontsize=16, fontweight='bold', color=colors['text_dark'])

# Divider line
ax.axvline(x=8, ymin=0.05, ymax=0.95, color='#d1d5db', linewidth=2, linestyle='--', zorder=0)

# === LEFT SIDE: LangGraph ===
ax.text(4, 11, 'LangGraph Hybrid', ha='center', fontsize=13, fontweight='bold',
        color=colors['text_dark'])

# Turn 1
ax.text(4, 10.2, 'Turn 1: User says "My name is Alice"', ha='center', fontsize=9,
        fontweight='bold', color=colors['text_light'])
create_box(ax, 4, 9.5, 3.2, 0.6, 'Graph State: {messages: []}',
           colors['orchestration'], colors['orchestration_border'], text_color=colors['text_dark'])

create_arrow(ax, 4, 9.2, 4, 8.6, color=colors['orchestration_border'])
create_box(ax, 4, 8.2, 3.2, 0.6, 'RAG Node executes',
           colors['rag'], colors['rag_border'])

create_arrow(ax, 4, 7.9, 4, 7.3, color=colors['orchestration_border'])
create_box(ax, 4, 6.9, 3.2, 0.6, 'MemorySaver Checkpoint',
           colors['checkpoint'], colors['checkpoint_border'], text_color='#92400e')

# Turn 2
ax.text(4, 6.2, 'Turn 2: User asks "What\'s my name?"', ha='center', fontsize=9,
        fontweight='bold', color=colors['text_light'])
create_box(ax, 4, 5.5, 3.2, 0.6, 'Auto-Load State ✓',
           colors['checkpoint'], colors['checkpoint_border'], text_color='#92400e')

create_arrow(ax, 4, 5.2, 4, 4.6, color=colors['orchestration_border'])
create_box(ax, 4, 4.2, 3.2, 0.6, 'RAG Node executes',
           colors['rag'], colors['rag_border'])

create_arrow(ax, 4, 3.9, 4, 3.3, color=colors['orchestration_border'])
create_box(ax, 4, 2.9, 3.2, 0.7, 'Response: "Your name is Alice" ✓',
           colors['orchestration'], colors['orchestration_border'], text_color=colors['text_dark'])

ax.text(4, 1.9, '✓ AUTOMATIC: No extra code needed',
        ha='center', fontsize=9, fontweight='bold', color='#22c55e')

# === RIGHT SIDE: LlamaIndex ===
ax.text(12, 11, 'LlamaIndex Pure', ha='center', fontsize=13, fontweight='bold',
        color=colors['text_dark'])

# Turn 1
ax.text(12, 10.2, 'Turn 1: User says "My name is Alice"', ha='center', fontsize=9,
        fontweight='bold', color=colors['text_light'])
create_box(ax, 12, 9.5, 3.2, 0.6, 'Load history (manual)',
           colors['data'], colors['data_border'], text_color='#6b21a8')

create_arrow(ax, 12, 9.2, 12, 8.6, color=colors['data_border'])
create_box(ax, 12, 8.2, 3.2, 0.6, 'RAG Node executes',
           colors['rag'], colors['rag_border'])

create_arrow(ax, 12, 7.9, 12, 7.3, color=colors['data_border'])
create_box(ax, 12, 6.9, 3.2, 0.6, 'Save to Memory (manual)',
           colors['data'], colors['data_border'], text_color='#6b21a8')

# Turn 2
ax.text(12, 6.2, 'Turn 2: User asks "What\'s my name?"', ha='center', fontsize=9,
        fontweight='bold', color=colors['text_light'])
create_box(ax, 12, 5.5, 3.2, 0.6, 'Load history (manual) ✓',
           colors['data'], colors['data_border'], text_color='#6b21a8')

create_arrow(ax, 12, 5.2, 12, 4.6, color=colors['data_border'])
create_box(ax, 12, 4.2, 3.2, 0.6, 'RAG Node executes',
           colors['rag'], colors['rag_border'])

create_arrow(ax, 12, 3.9, 12, 3.3, color=colors['data_border'])
create_box(ax, 12, 2.9, 3.2, 0.7, 'Response: "Your name is Alice" ✓',
           colors['orchestration'], colors['orchestration_border'], text_color=colors['text_dark'])

ax.text(12, 1.9, '⚠️ MANUAL: 1 line per step',
        ha='center', fontsize=9, fontweight='bold', color='#f59e0b')

# Legend
legend_elements = [
    mpatches.Patch(facecolor=colors['orchestration'], edgecolor=colors['orchestration_border'], label='Orchestration'),
    mpatches.Patch(facecolor=colors['data'], edgecolor=colors['data_border'], label='Events'),
    mpatches.Patch(facecolor=colors['rag'], edgecolor=colors['rag_border'], label='RAG Processing'),
    mpatches.Patch(facecolor=colors['checkpoint'], edgecolor=colors['checkpoint_border'], label='Memory Management'),
]
ax.legend(handles=legend_elements, loc='lower center', ncol=4, fontsize=9, frameon=True, bbox_to_anchor=(0.5, -0.05))

plt.tight_layout()
plt.savefig('C:\\Users\\ankit.m.b\\OneDrive - InTimeTec Visionsoft Pvt. Ltd.,\\Documents\\Projects\\MICRON\\diagrams\\3_complete_data_flow.png',
            dpi=300, bbox_inches='tight', facecolor='white')
print("✓ Created: 3_complete_data_flow.png")
plt.close()

print("\n✅ All diagrams created successfully!")
print("Location: C:\\Users\\ankit.m.b\\OneDrive - InTimeTec Visionsoft Pvt. Ltd.,\\Documents\\Projects\\MICRON\\diagrams\\")
