
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
    Play,
    TrendingUp,
    AlertTriangle,
    ShieldCheck,
    Activity,
    RefreshCw,
    BrainCircuit,
    CalendarDays,
    MapPin,
    ChartNoAxesCombined,
    Info
} from 'lucide-react';

import PageHeader from '../components/PageHeader';
import { apiService } from '../services/api';
import { TrendChart } from '../components/Charts';
import type { ForecastResponse } from '../types';

const defaultStates = [
    'Maharashtra',
    'Karnataka',
    'Uttar Pradesh',
    'Delhi',
    'Telangana',
    'Tamil Nadu',
    'West Bengal',
    'Gujarat'
];

const defaultCategories = [
    'Computer Related Offences',
    'Fraud',
    'Cheating',
    'Publication/transmission of obscene / sexually explicit act in electronic form',
    'Cyber Stalking/Bullying of Women/Children',
    'Cyber Blackmailing/Threatening',
    'Data theft',
    'Fake News on Social Media',
];

const durations = [1, 3, 6, 9, 12];

export default function Forecast() {
    const [states, setStates] = useState(defaultStates);
    const [categoriesList, setCategoriesList] = useState(defaultCategories);
    const [state, setState] = useState('Maharashtra');
    const [category, setCategory] = useState('Computer Related Offences');
    const [months, setMonths] = useState(6);

    const [result, setResult] = useState<ForecastResponse | null>(null);
    const [recommendations, setRecommendations] = useState<any[]>([]);

    const [error, setError] = useState('');
    const [busy, setBusy] = useState(false);
    const [statesLoading, setStatesLoading] = useState(true);

    const [usedFallbackStates, setUsedFallbackStates] = useState(false);

    useEffect(() => {
        let active = true;

        async function loadOptions() {
            try {
                const [statesRes, catsRes] = await Promise.all([
                    apiService.states(),
                    apiService.categories(),
                ]);

                if (active && Array.isArray(statesRes) && statesRes.length > 0) {
                    setStates(statesRes);
                    if (!statesRes.includes(state)) {
                        setState(statesRes[0]);
                    }
                }
                if (active && Array.isArray(catsRes) && catsRes.length > 0) {
                    setCategoriesList(catsRes);
                    if (!catsRes.includes(category)) {
                        setCategory(catsRes[0]);
                    }
                }
            } catch {
                if (active) {
                    setUsedFallbackStates(true);
                }
            } finally {
                if (active) {
                    setStatesLoading(false);
                }
            }
        }

        loadOptions();

        return () => {
            active = false;
        };
    }, []);

    async function runForecast(e?: React.FormEvent) {
        e?.preventDefault();

        if (!state || !category || !durations.includes(months)) {
            setError('Please select a valid state, category and forecast duration.');
            return;
        }

        setBusy(true);
        setError('');
        setResult(null);
        setRecommendations([]);

        try {
            const [response, recs] = await Promise.all([
                apiService.forecast({
                    state,
                    category,
                    months
                }),
                apiService.recommendations(state, category).catch(() => []),
            ]);

            setResult(response);
            setRecommendations(Array.isArray(recs) ? recs : []);
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : 'Unable to generate forecast. Please check your backend connection.'
            );
        } finally {
            setBusy(false);
        }
    }

    function resetForecast() {
        setState(states.includes('Maharashtra') ? 'Maharashtra' : states[0] || 'Maharashtra');
        setCategory(categoriesList[0] || 'Computer Related Offences');
        setMonths(6);
        setResult(null);
        setRecommendations([]);
        setError('');
    }

    const riskClass =
        result?.risk_level?.toLowerCase() || 'moderate';

    return (
        <>
            <PageHeader
                title="Cybercrime forecast"
                description="Choose a state, crime type, and time horizon to predict future cybercrime cases."
            />

            {/* Forecast configuration */}

            <section className="panel form-panel">
                <div className="panel-heading">
                    <div>
                        <h3>
                            <BrainCircuit size={17} color="#18191c" />
                            Configure forecast
                        </h3>

                        <p>Select your options below and click Generate forecast.</p>
                    </div>

                    <span className="tiny-tag">ML FORECAST</span>
                </div>

                <form onSubmit={runForecast}>
                    <div className="form-grid">

                        <label>
                            <span>
                                <MapPin size={13} /> SELECT STATE
                            </span>

                            <select
                                value={state}
                                onChange={(e) => setState(e.target.value)}
                                disabled={statesLoading || busy}
                                required
                            >
                                {states.map((s) => (
                                    <option value={s} key={s}>
                                        {s}
                                    </option>
                                ))}
                            </select>

                            {usedFallbackStates && (
                                <small>
                                    Demonstration state list. Backend states unavailable.
                                </small>
                            )}
                        </label>

                        <label>
                            <span>
                                <ShieldCheck size={13} /> CRIME CATEGORY
                            </span>

                            <select
                                value={category}
                                onChange={(e) => setCategory(e.target.value)}
                                disabled={statesLoading || busy}
                                required
                            >
                                {categoriesList.map((c) => (
                                    <option value={c} key={c}>
                                        {c}
                                    </option>
                                ))}
                            </select>
                        </label>

                        <label>
                            <span>
                                <CalendarDays size={13} /> FORECAST DURATION
                            </span>

                            <select
                                value={months}
                                onChange={(e) => setMonths(Number(e.target.value))}
                                disabled={busy}
                                required
                            >
                                {durations.map((n) => (
                                    <option value={n} key={n}>
                                        {n} {n === 1 ? 'Month' : 'Months'}
                                    </option>
                                ))}
                            </select>
                        </label>

                        <div className="form-action">
                            <button
                                type="submit"
                                className="button primary"
                                disabled={busy || statesLoading}
                            >
                                {busy ? (
                                    <>
                                        <span className="loader" />
                                        Generating...
                                    </>
                                ) : (
                                    <>
                                        <Play size={15} />
                                        Generate forecast
                                    </>
                                )}
                            </button>
                        </div>
                    </div>
                </form>

                <div className="forecast-form-footer">
                    <span>
                        <Info size={13} />
                        Results are generated live from your active dataset.
                    </span>

                    <button
                        type="button"
                        className="button secondary"
                        onClick={resetForecast}
                        disabled={busy}
                    >
                        <RefreshCw size={13} />
                        Reset
                    </button>
                </div>
            </section>

            {/* Error message */}

            {error && (
                <div className="notice error">
                    <AlertTriangle size={18} />

                    <div>
                        <b>Forecast generation failed</b>
                        <span>{error}</span>

                        <button
                            className="button secondary"
                            style={{ marginTop: 12 }}
                            onClick={() => runForecast()}
                            disabled={busy}
                        >
                            <RefreshCw size={13} />
                            Try again
                        </button>
                    </div>
                </div>
            )}

            {/* Loading state */}

            {busy && (
                <div className="panel placeholder">
                    <div className="loader" />

                    <h3>AI engine is processing your request</h3>

                    <p>
                        Requesting the forecasting service and waiting
                        for model-generated results.
                    </p>
                </div>
            )}

            {/* Forecast results */}

            {result && !busy && (
                <>
                    <div className="eyebrow" style={{ margin: '25px 0 14px' }}>
                        <span className="pulse-dot" /> FORECAST RESULTS
                    </div>

                    <div className="metric-grid result-metrics">

                        <div className="panel stat">
                            <div className="stat-top">
                                Predicted cases

                                <div className="icon-chip">
                                    <TrendingUp size={17} />
                                </div>
                            </div>

                            <div className="stat-value">
                                {result.predicted_cases.toLocaleString('en-IN')}
                            </div>

                            <small>
                                {result.state} · {result.horizon_months} months
                            </small>
                        </div>

                        <div className="panel stat">
                            <div className="stat-top">
                                Risk score

                                <div className="icon-chip">
                                    <ShieldCheck size={17} />
                                </div>
                            </div>

                            <div className="stat-value">
                                {result.risk_score}
                                <small>/100</small>
                            </div>

                            <span className={`risk-pill ${riskClass}`}>
                                {result.risk_level} risk
                            </span>
                        </div>

                        <div className="panel stat">
                            <div className="stat-top">
                                Confidence interval

                                <div className="icon-chip">
                                    <Activity size={17} />
                                </div>
                            </div>

                            {result.confidence_interval ? (
                                <>
                                    <div className="stat-value" style={{ fontSize: 20 }}>
                                        {result.confidence_interval.lower.toLocaleString('en-IN')}
                                        {' – '}
                                        {result.confidence_interval.upper.toLocaleString('en-IN')}
                                    </div>

                                    <small>
                                        Model-provided prediction interval
                                    </small>
                                </>
                            ) : (
                                <>
                                    <div className="stat-value">N/A</div>
                                    <small>Not provided by forecasting API</small>
                                </>
                            )}
                        </div>
                    </div>

                    {/* Prediction chart */}

                    <section className="panel chart-panel" style={{ marginTop: 16 }}>
                        <div className="panel-heading">
                            <div>
                                <h3>
                                    <ChartNoAxesCombined size={17} color="#7c3aed" />
                                    Historical vs predicted cases
                                </h3>

                                <p>
                                    {result.category} · {result.state}
                                </p>
                            </div>

                            <span className="tiny-tag">
                                {result.horizon_months} MONTH FORECAST
                            </span>
                        </div>

                        <div className="legend">
                            <i />
                            Historical

                            <i
                                className="purple-dot"
                                style={{ marginLeft: 12 }}
                            />
                            Predicted
                        </div>

                        <TrendChart
                            data={result.trend.map((x) => ({
                                month: x.period,
                                actual: x.actual,
                                predicted: x.predicted
                            }))}
                        />

                        <div className="explanation">
                            <b>
                                <BrainCircuit
                                    size={15}
                                    style={{
                                        display: 'inline',
                                        verticalAlign: 'middle',
                                        marginRight: 7
                                    }}
                                />
                                AI model explanation
                            </b>

                            <p>{result.explanation || 'No explanation provided by the forecasting API.'}</p>
                        </div>
                    </section>

                    {/* Result summary */}

                    <section className="panel form-panel" style={{ marginTop: 16 }}>
                        <div className="panel-heading">
                            <div>
                                <h3>
                                    <Activity size={17} color="#18191c" />
                                    Forecast summary
                                </h3>

                                <p>Summary of the returned prediction.</p>
                            </div>
                        </div>

                        <div className="forecast-summary-grid">
                            <div>
                                <small>SELECTED STATE</small>
                                <b>{result.state}</b>
                            </div>

                            <div>
                                <small>CRIME CATEGORY</small>
                                <b>{result.category}</b>
                            </div>

                            <div>
                                <small>FORECAST HORIZON</small>
                                <b>{result.horizon_months} months</b>
                            </div>

                            <div>
                                <small>RISK CLASSIFICATION</small>
                                <b className={`risk-text ${riskClass}`}>
                                    {result.risk_level}
                                </b>
                            </div>
                        </div>
                    </section>

                    {recommendations.length > 0 && (
                        <section className="panel form-panel" style={{ marginTop: 16 }}>
                            <div className="panel-heading">
                                <div>
                                    <h3>
                                        <ShieldCheck size={17} color="#16a34a" />
                                        Recommended solutions · {result.state}
                                    </h3>
                                    <p>Targeted prevention actions for {result.category}.</p>
                                </div>
                                <Link className="button secondary" to={`/prevention?state=${encodeURIComponent(result.state)}`}>
                                    Full state report →
                                </Link>
                            </div>
                            <div className="recommend-grid">
                                {recommendations.map((rec, i) => (
                                    <div className="panel recommendation" key={i}>
                                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%' }}>
                                            <b>{rec.title || rec.category}</b>
                                            {rec.priority && <span className="tiny-tag">{rec.priority}</span>}
                                        </div>
                                        {Array.isArray(rec.actions) && rec.actions.length > 0 ? (
                                            <ul className="insight-list">
                                                {rec.actions.map((act: string, j: number) => (
                                                    <li key={j}>{act}</li>
                                                ))}
                                            </ul>
                                        ) : (
                                            <p>{rec.description}</p>
                                        )}
                                    </div>
                                ))}
                            </div>
                        </section>
                    )}
                </>
            )}

            {/* Empty state */}

            {!result && !error && !busy && (
                <div className="panel placeholder">
                    <div className="about-emblem" style={{ margin: '0 auto 16px' }}>
                        <TrendingUp size={27} />
                    </div>

                    <h3>Your forecasting workspace is ready</h3>

                    <p>
                        Select a state, cybercrime category and prediction
                        duration. Click Generate forecast to request
                        results from your FastAPI forecasting service.
                    </p>
                </div>
            )}
        </>
    );
}
