'use client';

import React from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { ChartDataBlock, ResearchSource } from '@/types/nyx';

const CITE_REGEX = /(\[src:[a-zA-Z0-9_\-]+\])/g;

export function CitedProse({
  text,
  sourceIndexMap,
  onSelectCitation,
}: {
  text: string;
  sourceIndexMap: Map<string, { num: number; source: ResearchSource }>;
  onSelectCitation: (source: ResearchSource) => void;
}) {
  const paragraphs = text.split(/\n{2,}/).filter((p) => p.trim().length > 0);

  return (
    <div className="space-y-3 text-sm leading-[1.7] text-nyx-text">
      {paragraphs.map((para, pIdx) => {
        const parts = para.split(CITE_REGEX);
        return (
          <p key={pIdx} className="whitespace-pre-line">
            {parts.map((part, idx) => {
              const match = part.match(/^\[src:([a-zA-Z0-9_\-]+)\]$/);
              if (!match) {
                return <React.Fragment key={idx}>{part}</React.Fragment>;
              }
              const rawId = match[1] ?? '';
              const entry = sourceIndexMap.get(rawId);
              if (!entry) {
                return (
                  <span
                    key={idx}
                    className="mx-0.5 inline-flex items-center border border-nyx-amber/40 bg-nyx-amber-soft px-1 py-0.2 font-mono text-[10px] text-nyx-amber rounded-[2px]"
                  >
                    [{rawId}]
                  </span>
                );
              }
              return (
                <button
                  key={idx}
                  type="button"
                  onClick={() => onSelectCitation(entry.source)}
                  title={`${entry.source.title} (${entry.source.domain})`}
                  className="mx-0.5 inline-flex items-center border border-nyx-accent/40 bg-nyx-accent-soft px-1.5 py-0.2 font-mono text-[10px] font-semibold text-nyx-accent hover:bg-nyx-accent hover:text-white transition-colors rounded-[2px]"
                >
                  [{entry.num}]
                </button>
              );
            })}
          </p>
        );
      })}
    </div>
  );
}

export function ExtractedDataChart({ chart }: { chart: ChartDataBlock }) {
  if (!chart.data?.length) return null;

  return (
    <div className="border border-nyx-border bg-nyx-surface p-4 rounded-[4px]">
      <div className="flex items-baseline justify-between mb-3">
        <h4 className="text-xs font-semibold text-nyx-text">{chart.title}</h4>
        <span className="font-mono text-[11px] text-nyx-muted">{chart.unit}</span>
      </div>
      <div className="h-56 w-full">
        <ResponsiveContainer width="100%" height="100%">
          {chart.chart_type === 'line' ? (
            <LineChart data={chart.data}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E7E7E4" />
              <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#707070' }} />
              <YAxis tick={{ fontSize: 11, fill: '#707070' }} />
              <Tooltip />
              <Line
                type="monotone"
                dataKey="value"
                stroke="#315E55"
                strokeWidth={2}
                dot={{ r: 3, fill: '#315E55' }}
              />
            </LineChart>
          ) : (
            <BarChart data={chart.data}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E7E7E4" />
              <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#707070' }} />
              <YAxis tick={{ fontSize: 11, fill: '#707070' }} />
              <Tooltip />
              <Bar dataKey="value" fill="#315E55" radius={[2, 2, 0, 0]} />
            </BarChart>
          )}
        </ResponsiveContainer>
      </div>
    </div>
  );
}
