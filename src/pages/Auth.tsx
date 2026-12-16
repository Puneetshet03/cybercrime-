
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { useState } from 'react';
import { ShieldCheck, Activity, ArrowRight, LockKeyhole, Mail, User } from 'lucide-react';
import {
    GoogleAuthProvider,
    createUserWithEmailAndPassword,
    sendEmailVerification,
    signInWithEmailAndPassword,
    signInWithPopup,
    signOut,
    updateProfile,
    type UserCredential,
} from 'firebase/auth';
import CyberBackground3D from '../components/CyberBackground3D';
import { auth, formatFirebaseAuthError, googleProvider, validateLoginEmail } from '../firebase';
import { useAuth } from '../context/AuthContext';
import { apiService } from '../services/api';

function saveLocalAuditFallback(entry: {
    email: string;
    display_name?: string | null;
    auth_provider: string;
    event_type: string;
    validation_status: string;
    validation_notes: string;
}) {
    try {
        const key = 'cf_local_login_logs';
        const prev = JSON.parse(localStorage.getItem(key) || '[]');
        const next = [
            {
                id: Date.now(),
                ...entry,
                logged_in_at: new Date().toISOString(),
            },
            ...(Array.isArray(prev) ? prev : []),
        ].slice(0, 25);
        localStorage.setItem(key, JSON.stringify(next));
    } catch {
        // ignore storage errors
    }
}

async function verifyAndRecordSession(
    cred: UserCredential,
    provider: 'google.com' | 'password',
    eventType: 'login' | 'signup',
    googleAccessToken?: string | null
): Promise<void> {
    const email = (cred.user.email || '').trim().toLowerCase();
    const hasGoogleProvider = cred.user.providerData.some((p) => p.providerId === 'google.com');

    if (provider === 'google.com') {
        if (!email || !hasGoogleProvider || !cred.user.emailVerified) {
            await signOut(auth);
            const reason = 'Google account check failed: only verified Google accounts are permitted.';
            try {
                await apiService.verifyLogin({
                    email: email || 'unknown-google-account',
                    firebase_uid: cred.user.uid,
                    display_name: cred.user.displayName,
                    auth_provider: 'google.com',
                    event_type: 'login_failed',
                    email_verified: Boolean(cred.user.emailVerified),
                    client_error: reason,
                });
            } catch {
                saveLocalAuditFallback({
                    email: email || 'unknown',
                    display_name: cred.user.displayName,
                    auth_provider: 'google.com',
                    event_type: 'login_failed',
                    validation_status: 'rejected',
                    validation_notes: reason,
                });
            }
            throw new Error(reason);
        }
    }

    const idToken = await cred.user.getIdToken();
    try {
        await apiService.verifyLogin({
            email,
            firebase_uid: cred.user.uid,
            display_name: cred.user.displayName,
            auth_provider: provider,
            event_type: eventType,
            email_verified: Boolean(cred.user.emailVerified),
            id_token: idToken,
            google_access_token: googleAccessToken ?? null,
        });
    } catch (err) {
        const msg = err instanceof Error ? err.message : 'Login verification failed.';
        if (msg.includes('Cannot connect to the API')) {
            saveLocalAuditFallback({
                email,
                display_name: cred.user.displayName,
                auth_provider: provider,
                event_type: eventType,
                validation_status: cred.user.emailVerified ? 'verified' : 'unverified',
                validation_notes: 'Recorded locally (backend API offline).',
            });
            return;
        }
        await signOut(auth);
        throw new Error(msg);
    }
}

async function logFailedAttempt(email: string, provider: 'google.com' | 'password', reason: string) {
    try {
        await apiService.verifyLogin({
            email: email.trim().toLowerCase() || 'empty-email',
            auth_provider: provider,
            event_type: 'login_failed',
            email_verified: false,
            client_error: reason,
        });
    } catch {
        saveLocalAuditFallback({
            email: email.trim().toLowerCase() || 'empty-email',
            auth_provider: provider,
            event_type: 'login_failed',
            validation_status: 'rejected',
            validation_notes: reason,
        });
    }
}

function AuthShell({ children, title, sub }: { children: React.ReactNode; title: string; sub: string }) {
    return (
        <div className="auth-page">
            <div className="auth-visual">
                <CyberBackground3D variant="auth" />
                <div className="brand">
                    <div className="brand-mark"><Activity size={21} /></div>
                    <div>
                        <b>CYBER<span>FORECAST</span></b>
                        <small>INTELLIGENCE PLATFORM</small>
                    </div>
                </div>
                <div className="auth-orb">
                    <div className="auth-orb-ring" />
                    <ShieldCheck size={54} />
                </div>
                <div className="auth-copy">
                    <div className="eyebrow">NEXT-GEN CYBER INTELLIGENCE</div>
                    <h1>See the signal.<br /><span>Stay ahead.</span></h1>
                    <p>AI-powered forecasting and risk intelligence for a safer digital India.</p>
                </div>
                <div className="auth-foot">PREDICTIVE INTELLIGENCE / PROACTIVE DEFENCE</div>
            </div>
            <div className="auth-form-side">
                <div className="auth-form-wrap">
                    <div className="auth-mobile-brand"><ShieldCheck size={20} /> CYBERFORECAST AI</div>
                    <div className="eyebrow">SECURE ACCESS</div>
                    <h2>{title}</h2>
                    <p>{sub}</p>
                    {children}
                </div>
            </div>
        </div>
    );
}

export function Landing() {
    return (
        <div className="landing">
            <CyberBackground3D variant="landing" />
            <nav className="landing-nav">
                <div className="brand">
                    <div className="brand-mark"><Activity size={20} /></div>
                    <b>CYBER<span>FORECAST</span></b>
                </div>
                <div>
                    <Link to="/login">Sign in</Link>
                    <Link className="button primary" to="/signup">Get started <ArrowRight size={15} /></Link>
                </div>
            </nav>
            <section className="hero">
                <div className="hero-copy">
                    <div className="eyebrow"><span className="pulse-dot" /> AI-POWERED CYBERSECURITY INTELLIGENCE</div>
                    <h1>Predict threats.<br /><span>Protect tomorrow.</span></h1>
                    <p>Transform cybercrime data into forward-looking intelligence. Forecast emerging patterns, understand risk, and make prevention proactive.</p>
                    <div className="hero-actions">
                        <Link className="button primary" to="/login">Open intelligence dashboard <ArrowRight size={16} /></Link>
                    </div>
                    <div className="hero-note"><ShieldCheck size={16} /> Built for data-driven cyber risk analysis</div>
                </div>
                <div className="hero-visual">
                    <div className="holo-reticle">
                        <div className="holo-ring hr-outer" />
                        <div className="holo-ring hr-inner" />
                        <div className="holo-crosshair" />
                    </div>
                    <div className="floating-card fc-one"><span className="pulse-dot" /> LIVE SIGNAL MONITOR <b>3D Threat Mesh Active</b></div>
                    <div className="floating-card fc-two"><small>FORECAST ENGINE</small><b>Predictive analytics</b><span>Historical → Future</span></div>
                </div>
            </section>
            <section className="landing-features">
                <div><TrendingIcon /><b>Forecasting</b><span>Model-backed trend projections</span></div>
                <div><ShieldCheck /><b>Risk intelligence</b><span>State and category-level signals</span></div>
                <div><Activity /><b>Actionable insights</b><span>Support prevention decisions</span></div>
            </section>
            <div className="landing-footer">CYBERCRIME FORECAST AI <span>© 2026</span></div>
        </div>
    );
}
function TrendingIcon(){return <Activity size={22}/>}
export function Login() {
    const { user, loading } = useAuth();
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [error, setError] = useState('');
    const [busy, setBusy] = useState(false);
    const navigate = useNavigate();

    if (!loading && user) {
        return <Navigate to="/dashboard" replace />;
    }

    async function submit(e: React.FormEvent) {
        e.preventDefault();
        const emailErr = validateLoginEmail(email);
        if (emailErr) {
            setError(emailErr);
            void logFailedAttempt(email, 'password', emailErr);
            return;
        }
        if (password.length < 6) {
            const msg = 'Enter a password with at least 6 characters.';
            setError(msg);
            void logFailedAttempt(email, 'password', msg);
            return;
        }
        setBusy(true);
        setError('');
        try {
            const cred = await signInWithEmailAndPassword(auth, email.trim(), password);
            await verifyAndRecordSession(cred, 'password', 'login');
            navigate('/dashboard');
        } catch (err) {
            const msg = formatFirebaseAuthError(err);
            setError(msg);
            void logFailedAttempt(email, 'password', msg);
        } finally {
            setBusy(false);
        }
    }

    async function handleGoogleLogin() {
        setBusy(true);
        setError('');
        try {
            const cred = await signInWithPopup(auth, googleProvider);
            const oauthCred = GoogleAuthProvider.credentialFromResult(cred);
            await verifyAndRecordSession(cred, 'google.com', 'login', oauthCred?.accessToken);
            navigate('/dashboard');
        } catch (err) {
            const msg = formatFirebaseAuthError(err);
            setError(msg);
            void logFailedAttempt('google-popup', 'google.com', msg);
        } finally {
            setBusy(false);
        }
    }

    return (
        <AuthShell title="Welcome back" sub="Sign in to access your intelligence workspace.">
            <form className="auth-fields" onSubmit={submit}>
                <label>
                    EMAIL ADDRESS
                    <div className="input-icon">
                        <Mail size={16} />
                        <input
                            type="email"
                            placeholder="analyst@organization.in"
                            value={email}
                            onChange={(e) => setEmail(e.target.value)}
                            disabled={busy}
                            required
                        />
                    </div>
                </label>
                <label>
                    PASSWORD
                    <div className="input-icon">
                        <LockKeyhole size={16} />
                        <input
                            type="password"
                            placeholder="Enter your password"
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            disabled={busy}
                            required
                        />
                    </div>
                </label>
                {error && <div className="form-error">{error}</div>}
                <button className="button primary full-button" type="submit" disabled={busy}>
                    {busy ? 'Signing in…' : 'Sign in'} <ArrowRight size={16} />
                </button>
            </form>
            <div className="auth-divider"><span>or</span></div>
            <button
                type="button"
                className="button secondary full-button"
                onClick={handleGoogleLogin}
                disabled={busy}
            >
                Continue with Google
            </button>
            <div className="auth-switch">
                <span>New to the platform?</span> <Link to="/signup">Create an account</Link>
            </div>
            <small className="auth-disclaimer">FIREBASE AUTHENTICATION · Encrypted user session</small>
        </AuthShell>
    );
}

export function Signup() {
    const { user, loading } = useAuth();
    const [name, setName] = useState('');
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [error, setError] = useState('');
    const [busy, setBusy] = useState(false);
    const navigate = useNavigate();

    if (!loading && user) {
        return <Navigate to="/dashboard" replace />;
    }

    async function submit(e: React.FormEvent) {
        e.preventDefault();
        if (name.trim().length < 2) {
            const msg = 'Enter your full name (at least 2 characters).';
            setError(msg);
            void logFailedAttempt(email, 'password', msg);
            return;
        }
        const emailErr = validateLoginEmail(email);
        if (emailErr) {
            setError(emailErr);
            void logFailedAttempt(email, 'password', emailErr);
            return;
        }
        if (password.length < 6) {
            const msg = 'Enter a password of at least 6 characters.';
            setError(msg);
            void logFailedAttempt(email, 'password', msg);
            return;
        }
        setBusy(true);
        setError('');
        try {
            const cred = await createUserWithEmailAndPassword(auth, email.trim(), password);
            await updateProfile(cred.user, { displayName: name.trim() });
            try {
                await sendEmailVerification(cred.user);
            } catch {
                // non-blocking verification email trigger
            }
            await verifyAndRecordSession(cred, 'password', 'signup');
            navigate('/dashboard');
        } catch (err) {
            const msg = formatFirebaseAuthError(err);
            setError(msg);
            void logFailedAttempt(email, 'password', msg);
        } finally {
            setBusy(false);
        }
    }

    async function handleGoogleSignup() {
        setBusy(true);
        setError('');
        try {
            const cred = await signInWithPopup(auth, googleProvider);
            const oauthCred = GoogleAuthProvider.credentialFromResult(cred);
            await verifyAndRecordSession(cred, 'google.com', 'signup', oauthCred?.accessToken);
            navigate('/dashboard');
        } catch (err) {
            const msg = formatFirebaseAuthError(err);
            setError(msg);
            void logFailedAttempt('google-popup', 'google.com', msg);
        } finally {
            setBusy(false);
        }
    }

    return (
        <AuthShell title="Create your account" sub="Set up access to your cyber intelligence workspace.">
            <form className="auth-fields" onSubmit={submit}>
                <label>
                    FULL NAME
                    <div className="input-icon">
                        <User size={16} />
                        <input
                            value={name}
                            onChange={(e) => setName(e.target.value)}
                            placeholder="Your name"
                            disabled={busy}
                            required
                        />
                    </div>
                </label>
                <label>
                    EMAIL ADDRESS
                    <div className="input-icon">
                        <Mail size={16} />
                        <input
                            type="email"
                            value={email}
                            onChange={(e) => setEmail(e.target.value)}
                            placeholder="you@organization.in"
                            disabled={busy}
                            required
                        />
                    </div>
                </label>
                <label>
                    PASSWORD
                    <div className="input-icon">
                        <LockKeyhole size={16} />
                        <input
                            type="password"
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            placeholder="At least 6 characters"
                            disabled={busy}
                            required
                        />
                    </div>
                </label>
                {error && <div className="form-error">{error}</div>}
                <button className="button primary full-button" type="submit" disabled={busy}>
                    {busy ? 'Creating account…' : 'Create account'} <ArrowRight size={16} />
                </button>
            </form>
            <div className="auth-divider"><span>or</span></div>
            <button
                type="button"
                className="button secondary full-button"
                onClick={handleGoogleSignup}
                disabled={busy}
            >
                Sign up with Google
            </button>
            <div className="auth-switch">
                <span>Already registered?</span> <Link to="/login">Sign in</Link>
            </div>
            <small className="auth-disclaimer">FIREBASE AUTHENTICATION · Encrypted user session</small>
        </AuthShell>
    );
}
