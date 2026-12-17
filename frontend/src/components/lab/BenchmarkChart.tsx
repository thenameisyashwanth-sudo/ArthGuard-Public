import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { EvaluationResultArtifact } from '@/types/api';
export default function BenchmarkChart({
  artifact,
}: {
  artifact: EvaluationResultArtifact;
}) {
  const chartData = artifact.methods.map((m) => ({
    name: m.label,
    Precision: m.precision ?? null,
    Recall: m.recall ?? null,
    F1: m.f1 ?? null,
  }));
  return (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart
        data={chartData}
        margin={{ top: 10, right: 16, left: 0, bottom: 8 }}
      >
        <CartesianGrid strokeDasharray="3 3" stroke="#E5E5E5" />
        <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#222222' }} />
        <YAxis domain={[0, 1]} tick={{ fontSize: 12, fill: '#555555' }} />
        <Tooltip />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        <Bar
          dataKey="Precision"
          fill="#151515"
          radius={[3, 3, 0, 0]}
          isAnimationActive={false}
        />
        <Bar
          dataKey="Recall"
          fill="#747474"
          radius={[3, 3, 0, 0]}
          isAnimationActive={false}
        />
        <Bar
          dataKey="F1"
          fill="#BBBBBB"
          radius={[3, 3, 0, 0]}
          isAnimationActive={false}
        />
      </BarChart>
    </ResponsiveContainer>
  );
}
