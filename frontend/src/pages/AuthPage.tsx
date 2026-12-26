import { useState, type FormEvent } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { BookOpen, Lock, Mail, User } from 'lucide-react';
import { ApiError } from '../api/client';
import { useAuth } from '../context/auth-context';

export function AuthPage() {
  const { user, login, register } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (user) {
    return <Navigate to="/dashboard" replace />;
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);

    try {
      if (mode === 'login') {
        await login(email, password);
      } else {
        await register(email, fullName, password);
      }
      navigate('/dashboard');
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.detail);
      } else {
        setError('Authentication service unavailable. Please check the backend connection.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#060911] flex flex-col justify-center items-center px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <Link to="/" className="flex items-center justify-center gap-2.5">
          <span className="h-9 w-9 rounded-lg bg-[#d4af37]/15 border border-[#d4af37]/40 flex items-center justify-center text-[#e7c868]">
            <BookOpen className="h-4 w-4" />
          </span>
          <span className="font-display text-lg font-semibold tracking-wider text-[#f5f2eb]">
            MYTHVERSE AI
          </span>
        </Link>

        <div className="surface-panel-gold rounded-2xl p-6 sm:p-8 space-y-6">
          <div className="text-center space-y-1">
            <h1 className="font-display text-2xl font-semibold text-[#f5f2eb]">
              {mode === 'login' ? 'Sign In to Studio' : 'Create Creator Account'}
            </h1>
            <p className="text-xs text-slate-400">
              Access your mythology projects, research citations, and production pipeline.
            </p>
          </div>

          <div className="grid grid-cols-2 p-1 rounded-lg bg-[#070b15] border border-slate-800">
            <button
              type="button"
              id="tab-login"
              onClick={() => {
                setMode('login');
                setError(null);
              }}
              className={`py-2 rounded-md text-xs font-semibold transition-colors cursor-pointer ${
                mode === 'login'
                  ? 'bg-[#d4af37]/20 text-[#e7c868] border border-[#d4af37]/40'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              id="tab-register"
              onClick={() => {
                setMode('register');
                setError(null);
              }}
              className={`py-2 rounded-md text-xs font-semibold transition-colors cursor-pointer ${
                mode === 'register'
                  ? 'bg-[#d4af37]/20 text-[#e7c868] border border-[#d4af37]/40'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Register
            </button>
          </div>

          {error && (
            <div
              role="alert"
              className="rounded-lg bg-rose-950/50 border border-rose-500/40 px-4 py-3 text-xs text-rose-200"
            >
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'register' && (
              <div>
                <label htmlFor="auth-fullname" className="block text-xs font-medium text-slate-300 mb-1.5">
                  Full Name
                </label>
                <div className="relative">
                  <User className="h-4 w-4 text-slate-500 absolute left-3.5 top-3" />
                  <input
                    id="auth-fullname"
                    type="text"
                    required
                    minLength={2}
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="e.g., Ananya Rao"
                    className="w-full rounded-lg bg-[#070b15] border border-slate-800 pl-10 pr-3.5 py-2.5 text-sm text-[#f5f2eb] placeholder-slate-500 focus:outline-none focus:border-[#d4af37]/60"
                  />
                </div>
              </div>
            )}

            <div>
              <label htmlFor="auth-email" className="block text-xs font-medium text-slate-300 mb-1.5">
                Email Address
              </label>
              <div className="relative">
                <Mail className="h-4 w-4 text-slate-500 absolute left-3.5 top-3" />
                <input
                  id="auth-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="creator@mythverse.ai"
                  className="w-full rounded-lg bg-[#070b15] border border-slate-800 pl-10 pr-3.5 py-2.5 text-sm text-[#f5f2eb] placeholder-slate-500 focus:outline-none focus:border-[#d4af37]/60"
                />
              </div>
            </div>

            <div>
              <label htmlFor="auth-password" className="block text-xs font-medium text-slate-300 mb-1.5">
                Password
              </label>
              <div className="relative">
                <Lock className="h-4 w-4 text-slate-500 absolute left-3.5 top-3" />
                <input
                  id="auth-password"
                  type="password"
                  required
                  minLength={mode === 'register' ? 8 : 1}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={mode === 'register' ? 'Minimum 8 characters' : 'Enter your password'}
                  className="w-full rounded-lg bg-[#070b15] border border-slate-800 pl-10 pr-3.5 py-2.5 text-sm text-[#f5f2eb] placeholder-slate-500 focus:outline-none focus:border-[#d4af37]/60"
                />
              </div>
            </div>

            <button
              id="auth-submit-btn"
              type="submit"
              disabled={submitting}
              className="gold-action-btn w-full py-2.5 rounded-lg text-sm cursor-pointer"
            >
              {submitting
                ? mode === 'login'
                  ? 'Signing In...'
                  : 'Creating Account...'
                : mode === 'login'
                  ? 'Sign In'
                  : 'Create Account'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
