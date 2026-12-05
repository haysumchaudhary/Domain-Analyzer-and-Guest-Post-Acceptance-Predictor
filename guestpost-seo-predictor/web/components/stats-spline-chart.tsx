"use client";

import type { TrafficPoint } from "@/lib/types";

interface StatsSplineChartProps {
  points: TrafficPoint[];
  unitSuffix?: string;
}

export default function StatsSplineChart({
  points,
  unitSuffix = "K",
}: StatsSplineChartProps) {
  const safePoints =
    points.length >= 2
      ? points
      : [
          { label: "Mon", value: 1.2 },
          { label: "Tue", value: 2.1 },
          { label: "Wed", value: 3.4 },
          { label: "Thu", value: 2.0 },
          { label: "Fri", value: 4.2 },
          { label: "Sat", value: 3.3 },
          { label: "Sun", value: 2.6 },
        ];

  const width = 420;
  const height = 185;
  const padX = 28;
  const padTop = 30;
  const padBottom = 26;
  const plotW = width - padX * 2;
  const plotH = height - padTop - padBottom;

  const maxVal = Math.max(...safePoints.map((p) => p.value), 1);
  const yCeiling = maxVal * 1.2;

  const coords = safePoints.map((pt, idx) => {
    const x = padX + (idx / Math.max(1, safePoints.length - 1)) * plotW;
    const y = padTop + plotH - (pt.value / yCeiling) * plotH;
    return { x, y, ...pt };
  });

  // Build smooth Catmull-Rom-like cubic Bezier path
  let pathD = `M ${coords[0].x.toFixed(1)} ${coords[0].y.toFixed(1)}`;
  for (let i = 0; i < coords.length - 1; i++) {
    const curr = coords[i];
    const next = coords[i + 1];
    const ctrlX = (curr.x + next.x) / 2;
    pathD += ` C ${ctrlX.toFixed(1)} ${curr.y.toFixed(1)}, ${ctrlX.toFixed(
      1
    )} ${next.y.toFixed(1)}, ${next.x.toFixed(1)} ${next.y.toFixed(1)}`;
  }

  return (
    <div className="w-full overflow-hidden">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="h-auto w-full select-none"
        role="img"
        aria-label="Traffic and editorial screening statistics spline chart"
      >
        {/* Horizontal subtle grid lines */}
        {[0.25, 0.5, 0.75, 1.0].map((frac) => {
          const gy = padTop + plotH * (1 - frac);
          return (
            <line
              key={frac}
              x1={padX}
              x2={width - padX}
              y1={gy}
              y2={gy}
              stroke="#ECECEF"
              strokeWidth="1"
            />
          );
        })}

        {/* Smooth black curve */}
        <path
          d={pathD}
          fill="none"
          stroke="#0D0D10"
          strokeWidth="2.4"
          strokeLinecap="round"
        />

        {/* Points, floating pill tooltips, and X labels */}
        {coords.map((pt) => (
          <g key={pt.label}>
            <circle
              cx={pt.x}
              cy={pt.y}
              r="4.2"
              fill="#0D0D10"
              stroke="#FFFFFF"
              strokeWidth="1.5"
            />
            <g transform={`translate(${pt.x}, ${pt.y - 16})`}>
              <rect
                x="-19"
                y="-11"
                width="38"
                height="18"
                rx="6"
                fill="#FFFFFF"
                stroke="#E4E4E7"
                strokeWidth="1"
              />
              <text
                x="0"
                y="1"
                textAnchor="middle"
                fontSize="9.5"
                fontWeight="700"
                fill="#0D0D10"
              >
                {pt.value}
                {unitSuffix}
              </text>
            </g>
            <text
              x={pt.x}
              y={height - 6}
              textAnchor="middle"
              fontSize="10.5"
              fill="#71717A"
            >
              {pt.label.toLowerCase()}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}
