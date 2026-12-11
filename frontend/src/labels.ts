export type LabelBox = {
  id: string;
  text: string;
  cx: number;
  top: number;
};

export type PlacedLabel = {
  id: string;
  text: string;
  x: number;
  y: number;
};

export function placeLabels(items: LabelBox[]): PlacedLabel[] {
  const sorted = [...items].sort((a, b) => a.cx - b.cx || a.top - b.top);
  const groups: LabelBox[][] = [];
  for (const item of sorted) {
    const group = groups.find((candidate) =>
      candidate.some(
        (other) => Math.abs(other.cx - item.cx) < 14 && Math.abs(other.top - item.top) < 86,
      ),
    );
    if (group) group.push(item);
    else groups.push([item]);
  }

  const placed: PlacedLabel[] = [];
  for (const group of groups) {
    const ordered = [...group].sort((a, b) => a.top - b.top);
    const anchor = Math.min(...ordered.map((item) => item.top));
    const center = ordered.reduce((sum, item) => sum + item.cx, 0) / ordered.length;
    ordered.forEach((item, index) => {
      placed.push({
        id: item.id,
        text: item.text,
        x: center,
        y: anchor - 6 - (ordered.length - index) * 15,
      });
    });
  }
  return placed;
}
