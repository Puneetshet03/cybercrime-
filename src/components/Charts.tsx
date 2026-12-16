import {
    ResponsiveContainer,
    AreaChart,
    Area,
    CartesianGrid,
    XAxis,
    YAxis,
    Tooltip,
    BarChart,
    Bar,
    PieChart,
    Pie,
    Cell,
    Legend,
} from 'recharts';

const colors = [
    '#a799f7', // Soft Lavender
    '#18191c', // Matte Charcoal
    '#c7f244', // Acid Lime
    '#fb923c', // Tangerine
    '#0ea5e9', // Sky Blue
    '#f43f5e', // Coral Rose
    '#10b981', // Emerald
    '#8b5cf6', // Violet
    '#eab308', // Gold
    '#64748b', // Slate
];

const stateBarPalette = [
    '#a799f7', // Lavender
    '#18191c', // Charcoal
    '#c7f244', // Acid Lime
    '#0ea5e9', // Sky Blue
    '#fb7185', // Coral Rose
];

const tooltipProps = {
    contentStyle: {
        background: '#18191c',
        border: '1px solid #2e3038',
        borderRadius: 12,
        color: '#ffffff',
        boxShadow: '0 10px 26px rgba(0, 0, 0, 0.25)',
    },
    itemStyle: { color: '#ffffff' },
    labelStyle: { color: '#d4f55e' },
};

const formatCases = (value: unknown) =>
    typeof value === 'number' ? value.toLocaleString('en-IN') : String(value ?? '');

export function TrendChart({ data, dark = false }: { data: any[]; dark?: boolean }) {
    const gridStroke = dark ? 'rgba(255, 255, 255, 0.08)' : 'rgba(17, 24, 39, 0.08)';
    const axisStroke = dark ? '#9ca3af' : '#6b7280';
    const actualColor = dark ? '#d4f55e' : '#18191c';
    const predictedColor = dark ? '#beb4f8' : '#7c3aed';

    return (
        <div className="chart" style={{ height: dark ? 225 : 290 }}>
            <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data} margin={{ top: 12, right: 16, left: 6, bottom: 4 }}>
                    <defs>
                        <linearGradient id={dark ? 'actualFillDark' : 'actualFillLight'} x1="0" y1="0" x2="0" y2="1">
                            <stop offset="0%" stopColor={actualColor} stopOpacity={dark ? 0.34 : 0.2} />
                            <stop offset="100%" stopColor={actualColor} stopOpacity={0} />
                        </linearGradient>
                    </defs>
                    <CartesianGrid stroke={gridStroke} strokeDasharray="3 3" />
                    <XAxis dataKey="month" stroke={axisStroke} tick={{ fontSize: 11 }} />
                    <YAxis stroke={axisStroke} tick={{ fontSize: 11 }} />
                    <Tooltip {...tooltipProps} formatter={formatCases} />
                    <Area
                        type="monotone"
                        dataKey="actual"
                        stroke={actualColor}
                        fill={`url(#${dark ? 'actualFillDark' : 'actualFillLight'})`}
                        strokeWidth={2.8}
                    />
                    <Area
                        type="monotone"
                        dataKey="predicted"
                        stroke={predictedColor}
                        fill="none"
                        strokeWidth={2.8}
                        strokeDasharray="6 5"
                    />
                </AreaChart>
            </ResponsiveContainer>
        </div>
    );
}

export function CategoryChart({ data }: { data: any[] }) {
    return (
        <div className="chart" style={{ height: 315 }}>
            <ResponsiveContainer width="100%" height="100%">
                <PieChart margin={{ top: 4, right: 8, bottom: 4, left: 8 }}>
                    <Pie
                        data={data}
                        dataKey="cases"
                        nameKey="category"
                        cx="50%"
                        cy="44%"
                        innerRadius={56}
                        outerRadius={86}
                        paddingAngle={2.5}
                        stroke="#ffffff"
                        strokeWidth={2}
                    >
                        {data.map((_, i) => (
                            <Cell key={i} fill={colors[i % colors.length]} />
                        ))}
                    </Pie>
                    <Tooltip
                        {...tooltipProps}
                        formatter={(value: unknown, name: unknown) => [
                            `${formatCases(value)} cases`,
                            String(name ?? ''),
                        ]}
                    />
                    <Legend
                        iconType="circle"
                        iconSize={9}
                        verticalAlign="bottom"
                        wrapperStyle={{ fontSize: 11, color: '#374151', lineHeight: '18px', paddingTop: 6 }}
                        formatter={(value: string) => (value.length > 22 ? `${value.slice(0, 20)}…` : value)}
                    />
                </PieChart>
            </ResponsiveContainer>
        </div>
    );
}

export function StateChart({ data }: { data: any[] }) {
    return (
        <div className="chart" style={{ height: 315 }}>
            <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data} layout="vertical" margin={{ left: 10, right: 20, top: 8, bottom: 8 }}>
                    <CartesianGrid stroke="rgba(17, 24, 39, 0.08)" strokeDasharray="3 3" />
                    <XAxis type="number" stroke="#6b7280" tick={{ fontSize: 11 }} />
                    <YAxis
                        type="category"
                        dataKey="state"
                        stroke="#6b7280"
                        width={116}
                        tick={{ fontSize: 12, fill: '#1f2937' }}
                    />
                    <Tooltip {...tooltipProps} formatter={(v: unknown) => [`${formatCases(v)} cases`, 'Cases']} />
                    <Bar dataKey="cases" radius={[0, 10, 10, 0]}>
                        {data.map((_, i) => (
                            <Cell key={i} fill={stateBarPalette[i % stateBarPalette.length]} />
                        ))}
                    </Bar>
                </BarChart>
            </ResponsiveContainer>
        </div>
    );
}
