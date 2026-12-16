import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { updateProfile } from 'firebase/auth';
import {
  Check,
  ChevronDown,
  History,
  LogOut,
  Pencil,
  ShieldCheck,
  User,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { formatFirebaseAuthError } from '../firebase';
import { apiService, type UserLoginLogItem } from '../services/api';

interface UserProfile {
  name: string;
  email: string;
  role: string;
  organization: string;
}

function metaKey(uid?: string): string {
  return uid ? `cf_user_meta_${uid}` : 'cf_user_profile';
}

function loadMeta(uid?: string): { role: string; organization: string } {
  try {
    const raw = localStorage.getItem(metaKey(uid));
    if (raw) {
      const parsed = JSON.parse(raw);
      return {
        role: String(parsed?.role || 'Cyber Analyst'),
        organization: String(parsed?.organization || 'SOC India'),
      };
    }
  } catch {
    // ignore storage errors
  }
  return { role: 'Cyber Analyst', organization: 'SOC India' };
}

function getInitials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return 'CF';
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
  return `${words[0][0]}${words[words.length - 1][0]}`.toUpperCase();
}

export default function ProfileMenu() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const rootRef = useRef<HTMLDivElement | null>(null);

  const deriveProfile = (): UserProfile => {
    const email = user?.email || 'analyst@cyberforecast.in';
    const fallbackName = email
      .split('@')[0]
      .replace(/[._-]+/g, ' ')
      .replace(/\b\w/g, (c) => c.toUpperCase());
    const meta = loadMeta(user?.uid);
    return {
      name: user?.displayName || fallbackName,
      email,
      role: meta.role,
      organization: meta.organization,
    };
  };

  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState(false);
  const [showLogs, setShowLogs] = useState(false);
  const [logsLoading, setLogsLoading] = useState(false);
  const [loginLogs, setLoginLogs] = useState<UserLoginLogItem[]>([]);
  const [saving, setSaving] = useState(false);
  const [profile, setProfile] = useState<UserProfile>(deriveProfile);
  const [draft, setDraft] = useState<UserProfile>(profile);
  const [error, setError] = useState('');
  const [savedMsg, setSavedMsg] = useState('');

  useEffect(() => {
    const next = deriveProfile();
    setProfile(next);
    setDraft(next);
  }, [user?.uid, user?.displayName, user?.email]);

  useEffect(() => {
    function handleOutside(e: MouseEvent) {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
        setEditing(false);
        setError('');
      }
    }
    function handleEsc(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        setOpen(false);
        setEditing(false);
        setError('');
      }
    }
    document.addEventListener('mousedown', handleOutside);
    document.addEventListener('keydown', handleEsc);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      document.removeEventListener('keydown', handleEsc);
    };
  }, []);

  function toggleMenu() {
    setOpen((prev) => {
      const next = !prev;
      if (next) {
        setDraft(profile);
        setEditing(false);
        setShowLogs(false);
        setError('');
        setSavedMsg('');
      }
      return next;
    });
  }

  async function toggleLogs() {
    const next = !showLogs;
    setShowLogs(next);
    if (!next) return;
    setLogsLoading(true);
    try {
      const res = await apiService.loginLogs(user?.email || undefined, user?.uid, 6);
      setLoginLogs(res.logs || []);
    } catch {
      try {
        const local = JSON.parse(localStorage.getItem('cf_local_login_logs') || '[]');
        setLoginLogs(Array.isArray(local) ? local.slice(0, 6) : []);
      } catch {
        setLoginLogs([]);
      }
    } finally {
      setLogsLoading(false);
    }
  }

  function startEdit() {
    setDraft(profile);
    setEditing(true);
    setError('');
    setSavedMsg('');
  }

  async function saveEdit(e: React.FormEvent) {
    e.preventDefault();
    const cleanName = draft.name.trim();
    const cleanRole = draft.role.trim() || 'Cyber Analyst';
    const cleanOrg = draft.organization.trim() || 'SOC India';

    if (cleanName.length < 2) {
      setError('Enter a name with at least 2 characters.');
      return;
    }

    setSaving(true);
    setError('');
    try {
      if (user) {
        await updateProfile(user, { displayName: cleanName });
      }
      localStorage.setItem(
        metaKey(user?.uid),
        JSON.stringify({ role: cleanRole, organization: cleanOrg })
      );
      setProfile({
        name: cleanName,
        email: profile.email,
        role: cleanRole,
        organization: cleanOrg,
      });
      setEditing(false);
      setSavedMsg('Profile saved');
      setTimeout(() => setSavedMsg(''), 2500);
    } catch (err) {
      setError(formatFirebaseAuthError(err));
    } finally {
      setSaving(false);
    }
  }

  async function handleLogout() {
    setOpen(false);
    await logout();
    navigate('/login');
  }

  const initials = getInitials(profile.name);
  const isGoogleAccount = Boolean(user?.providerData?.some((p) => p.providerId === 'google.com'));
  const verificationLabel = user?.emailVerified
    ? isGoogleAccount
      ? 'Verified Google'
      : 'Email Verified'
    : 'Unverified Email';

  return (
    <div className="profile-menu-root" ref={rootRef}>
      <button
        type="button"
        className="profile-trigger"
        onClick={toggleMenu}
        aria-expanded={open}
        aria-label="Open profile viewer"
      >
        <span className="avatar">{initials}</span>
        <span className="profile-trigger-meta">
          <b>{profile.name}</b>
          <small>{profile.role}</small>
        </span>
        <ChevronDown size={14} className={open ? 'rotated' : ''} />
      </button>

      {open && (
        <div className="profile-dropdown" role="dialog" aria-label="User profile">
          <div className="profile-card-head">
            <span className="avatar profile-avatar-lg">{initials}</span>
            <div className="profile-head-info">
              <b>{profile.name}</b>
              <span>{profile.email}</span>
              <small>
                <ShieldCheck size={12} /> {profile.role} · {profile.organization}
              </small>
            </div>
          </div>

          {savedMsg && <div className="profile-saved">{savedMsg}</div>}

          {!editing ? (
            <>
              <div className="profile-details-grid">
                <div>
                  <small>ACCOUNT NAME</small>
                  <b>{profile.name}</b>
                </div>
                <div>
                  <small>ORGANIZATION</small>
                  <b>{profile.organization}</b>
                </div>
                <div>
                  <small>ACCOUNT STATUS</small>
                  <b>{verificationLabel}</b>
                </div>
              </div>

              {showLogs && (
                <div className="profile-logs-list" aria-label="Recent login activity">
                  {logsLoading ? (
                    <small>Loading login logs…</small>
                  ) : loginLogs.length === 0 ? (
                    <small>No login activity recorded yet.</small>
                  ) : (
                    loginLogs.map((log) => (
                      <div key={log.id} className="profile-log-item">
                        <div>
                          <b>{log.event_type.replace('_', ' ')}</b>
                          <small>
                            {log.auth_provider} ·{' '}
                            {log.logged_in_at
                              ? new Date(log.logged_in_at).toLocaleString()
                              : 'Recent'}
                          </small>
                        </div>
                        <span className={`profile-log-badge ${log.validation_status}`}>
                          {log.validation_status}
                        </span>
                      </div>
                    ))
                  )}
                </div>
              )}

              <div className="profile-menu-actions">
                <button
                  type="button"
                  className="profile-action-btn"
                  onClick={toggleLogs}
                >
                  <History size={14} /> {showLogs ? 'Hide login activity' : 'Login activity'}
                </button>
                <button
                  type="button"
                  className="profile-action-btn"
                  onClick={startEdit}
                >
                  <Pencil size={14} /> Edit profile
                </button>
                <button
                  type="button"
                  className="profile-action-btn danger"
                  onClick={handleLogout}
                >
                  <LogOut size={14} /> Log out
                </button>
              </div>
            </>
          ) : (
            <form className="profile-edit-form" onSubmit={saveEdit}>
              <label>
                <span>
                  <User size={12} /> FULL NAME
                </span>
                <input
                  type="text"
                  value={draft.name}
                  onChange={(e) => setDraft({ ...draft, name: e.target.value })}
                  disabled={saving}
                  required
                />
              </label>
              <label>
                <span>EMAIL ADDRESS (FIREBASE)</span>
                <input type="email" value={profile.email} disabled />
              </label>
              <label>
                <span>ROLE / TITLE</span>
                <input
                  type="text"
                  value={draft.role}
                  onChange={(e) => setDraft({ ...draft, role: e.target.value })}
                  disabled={saving}
                />
              </label>
              <label>
                <span>ORGANIZATION</span>
                <input
                  type="text"
                  value={draft.organization}
                  onChange={(e) =>
                    setDraft({ ...draft, organization: e.target.value })
                  }
                  disabled={saving}
                />
              </label>
              {error && <div className="form-error">{error}</div>}
              <div className="profile-edit-buttons">
                <button type="submit" className="button primary" disabled={saving}>
                  <Check size={14} /> {saving ? 'Saving…' : 'Save'}
                </button>
                <button
                  type="button"
                  className="button secondary"
                  onClick={() => {
                    setEditing(false);
                    setError('');
                  }}
                  disabled={saving}
                >
                  <X size={14} /> Cancel
                </button>
              </div>
            </form>
          )}
        </div>
      )}
    </div>
  );
}
