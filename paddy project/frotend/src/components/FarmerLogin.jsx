import React, { useState, useEffect, useRef } from 'react';
import {
  login,
  requestLoginOtp,
  resendLoginOtp,
  verifyLoginOtp,
  logout as authLogout,
  SMS_LANGUAGE_OPTIONS,
  getPreferredSmsLanguage,
  setPreferredSmsLanguage,
} from '../services/auth';
import sunriseBg from '../assets/Golden-Hour Rice Field Plowing.png';

/**
 * FarmerLogin Component (Route: '/')
 * Default entry point for agricultural producers.
 * Authenticates using registered Mobile Number + Argon2id Password.
 * Guarantees Farmers cannot access Admin portals and Admins cannot access Farmer Dashboard.
 */
const FarmerLogin = ({ onLogin, onSwitchToRegister, onSwitchToAdmin, onForgotPassword, sessionNotice = '' }) => {
  const [mobileNumber, setMobileNumber] = useState(() => {
    if (typeof window !== 'undefined') {
      return localStorage.getItem('rememberedFarmerMobile') || localStorage.getItem('rememberedIdentifier') || '';
    }
    return '';
  });
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(() => {
    if (typeof window !== 'undefined') {
      return Boolean(localStorage.getItem('rememberedFarmerMobile') || localStorage.getItem('rememberedIdentifier'));
    }
    return false;
  });
  const [error, setError] = useState('');
  const [infoNotice, setInfoNotice] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  // Login mode: 'password' | 'otp'
  const [loginMethod, setLoginMethod] = useState('password');
  const [otpStep, setOtpStep] = useState('mobile'); // 'mobile' | 'verify'
  const [otpSessionId, setOtpSessionId] = useState('');
  const [otpMaskedMobile, setOtpMaskedMobile] = useState('');
  const [otpDigits, setOtpDigits] = useState(['', '', '', '', '', '']);
  const [devOtpHint, setDevOtpHint] = useState('');
  const [otpCooldown, setOtpCooldown] = useState(0);
  const [otpExpiresIn, setOtpExpiresIn] = useState(300);
  const [otpSmsLanguage, setOtpSmsLanguage] = useState(() => getPreferredSmsLanguage());
  const otpInputRefs = useRef([]);

  useEffect(() => {
    if (sessionNotice) {
      setError(sessionNotice);
    }
  }, [sessionNotice]);

  // Reset all input fields upon logout or session termination
  useEffect(() => {
    const handleLogoutReset = () => {
      setMobileNumber('');
      setPassword('');
      setRememberMe(false);
      setError('');
      setInfoNotice('');
      setShowPassword(false);
      setLoginMethod('password');
      setOtpStep('mobile');
      setOtpSessionId('');
      setOtpMaskedMobile('');
      setOtpDigits(['', '', '', '', '', '']);
      setDevOtpHint('');
      setOtpCooldown(0);
      setOtpExpiresIn(300);
    };

    window.addEventListener('auth:logout', handleLogoutReset);
    window.addEventListener('auth:session-expired', handleLogoutReset);

    return () => {
      window.removeEventListener('auth:logout', handleLogoutReset);
      window.removeEventListener('auth:session-expired', handleLogoutReset);
    };
  }, []);

  // Resend cooldown timer (60s)
  useEffect(() => {
    if (otpCooldown <= 0) return undefined;
    const timer = setInterval(() => {
      setOtpCooldown((prev) => (prev > 1 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [otpCooldown]);

  // OTP expiration timer (5m)
  useEffect(() => {
    if (loginMethod !== 'otp' || otpStep !== 'verify' || otpExpiresIn <= 0) return undefined;
    const timer = setInterval(() => {
      setOtpExpiresIn((prev) => {
        if (prev <= 1) {
          setError('Login OTP has expired. Please request a new code.');
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [loginMethod, otpStep, otpExpiresIn]);

  const formatTimer = (secs) => {
    const mins = Math.floor(secs / 60);
    const rem = secs % 60;
    return `${String(mins).padStart(2, '0')}:${String(rem).padStart(2, '0')}`;
  };

  const completeFarmerSignIn = (response, cleanMobile) => {
    if (response.success && response.user) {
      if (response.user.role !== 'farmer') {
        authLogout();
        setError('This portal is for farmers only. Administrators must sign in at /admin/login.');
        return;
      }

      if (rememberMe && typeof window !== 'undefined') {
        localStorage.setItem('rememberedFarmerMobile', cleanMobile);
      } else if (typeof window !== 'undefined') {
        localStorage.removeItem('rememberedFarmerMobile');
      }

      onLogin(response.user);
    } else {
      setError(response.message || 'Authentication failed.');
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setInfoNotice('');

    const cleanMobile = mobileNumber.trim();
    if (!cleanMobile) {
      setError('Please enter your registered mobile number.');
      return;
    }
    if (!password) {
      setError('Please enter your password.');
      return;
    }

    setIsLoading(true);

    try {
      const response = await login(cleanMobile, password, rememberMe);
      completeFarmerSignIn(response, cleanMobile);
    } catch {
      setError('Unable to connect to authentication server. Please check backend status.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleSwitchMethod = (method) => {
    setLoginMethod(method);
    setError('');
    setInfoNotice('');
  };

  const handleRequestLoginOtp = async (e) => {
    if (e) e.preventDefault();
    setError('');
    setInfoNotice('');

    const cleanMobile = mobileNumber.trim();
    if (!cleanMobile) {
      setError('Please enter your registered mobile number.');
      return;
    }

    setIsLoading(true);
    try {
      const resp = await requestLoginOtp(cleanMobile, otpSmsLanguage);
      if (resp.success) {
        setOtpSessionId(resp.sessionId);
        setOtpMaskedMobile(resp.maskedMobile || cleanMobile);
        setOtpCooldown(resp.cooldownSeconds || 60);
        setOtpExpiresIn(resp.expiresInSeconds || 300);
        setOtpDigits(['', '', '', '', '', '']);
        setDevOtpHint(resp.devOtp || '');
        setInfoNotice('Login OTP sent to your registered mobile number.');
        setOtpStep('verify');
        setTimeout(() => {
          if (otpInputRefs.current[0]) {
            otpInputRefs.current[0].focus();
          }
        }, 120);
      } else {
        setError(resp.message || 'Unable to send login OTP.');
      }
    } catch {
      setError('Unable to connect to authentication server. Please check backend status.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleResendLoginOtp = async () => {
    if (otpCooldown > 0 || isLoading) return;
    setError('');
    setInfoNotice('');
    setIsLoading(true);

    try {
      const resp = await resendLoginOtp(otpSessionId, otpSmsLanguage);
      if (resp.success) {
        setOtpCooldown(resp.cooldownSeconds || 60);
        setOtpExpiresIn(resp.expiresInSeconds || 300);
        setOtpDigits(['', '', '', '', '', '']);
        setDevOtpHint(resp.devOtp || '');
        setInfoNotice('A fresh 6-digit login OTP has been sent to your mobile.');
        setTimeout(() => {
          if (otpInputRefs.current[0]) {
            otpInputRefs.current[0].focus();
          }
        }, 120);
      } else {
        setError(resp.message || 'Unable to resend login OTP.');
      }
    } catch {
      setError('Failed to resend verification code.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleOtpDigitChange = (index, value) => {
    setError('');
    const digit = value.replace(/\D/g, '');
    if (!digit) {
      const updated = [...otpDigits];
      updated[index] = '';
      setOtpDigits(updated);
      return;
    }
    const updated = [...otpDigits];
    updated[index] = digit[digit.length - 1];
    setOtpDigits(updated);
    if (index < 5 && otpInputRefs.current[index + 1]) {
      otpInputRefs.current[index + 1].focus();
    }
  };

  const handleOtpKeyDown = (index, e) => {
    if (e.key === 'Backspace' && !otpDigits[index] && index > 0 && otpInputRefs.current[index - 1]) {
      otpInputRefs.current[index - 1].focus();
    }
  };

  const handleOtpPaste = (e) => {
    e.preventDefault();
    const pasted = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, 6);
    if (!pasted) return;
    const updated = ['', '', '', '', '', ''];
    for (let i = 0; i < pasted.length; i++) {
      updated[i] = pasted[i];
    }
    setOtpDigits(updated);
    const focusIdx = Math.min(pasted.length, 5);
    if (otpInputRefs.current[focusIdx]) {
      otpInputRefs.current[focusIdx].focus();
    }
  };

  const handleVerifyLoginOtp = async (e) => {
    e.preventDefault();
    setError('');
    setInfoNotice('');

    const fullOtp = otpDigits.join('');
    if (fullOtp.length !== 6) {
      setError('Please enter the complete 6-digit OTP.');
      return;
    }
    if (otpExpiresIn <= 0) {
      setError('Login OTP has expired. Please request a new code.');
      return;
    }

    setIsLoading(true);
    try {
      const response = await verifyLoginOtp(otpSessionId, fullOtp, mobileNumber.trim(), rememberMe);
      completeFarmerSignIn(response, mobileNumber.trim());
    } catch {
      setError('Unable to verify login OTP with server.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <>
      <style>{`
        .farmer-split-wrapper {
          min-height: 100vh;
          width: 100%;
          display: flex;
          align-items: center;
          justify-content: center;
          padding: 1.5rem 1rem;
          box-sizing: border-box;
          position: relative;
          z-index: 10;
        }
        .farmer-split-card {
          display: flex;
          flex-direction: row;
          width: 100%;
          max-width: 850px;
          min-height: 440px;
          border-radius: 28px;
          overflow: hidden;
          box-shadow: 0 20px 50px -15px rgba(0, 0, 0, 0.4), 0 0 0 1px rgba(255, 255, 255, 0.1);
          background-color: #cdd1c7;
        }
        .farmer-split-left {
          flex: 1 1 50%;
          position: relative;
          background-color: #07583c;
          background-image: linear-gradient(rgba(7, 88, 60, 0.72), rgba(7, 88, 60, 0.82)), url('${sunriseBg}');
          background-size: cover;
          background-position: center;
          background-repeat: no-repeat;
          padding: 2.75rem 2.25rem;
          display: flex;
          flex-direction: column;
          justify-content: center;
          box-sizing: border-box;
          color: #ffffff;
        }
        .farmer-split-right {
          flex: 1 1 50%;
          background-color: #cdd1c7;
          padding: 2.5rem 2.25rem;
          display: flex;
          flex-direction: column;
          justify-content: center;
          align-items: center;
          box-sizing: border-box;
        }
        .farmer-input-field {
          width: 100%;
          height: 44px;
          background-color: #ffffff;
          border: 1.5px solid #bdc6bc;
          border-radius: 14px;
          font-size: 0.9rem;
          color: #111827;
          outline: none;
          box-sizing: border-box;
          transition: all 0.2s ease;
        }
        .farmer-input-field:focus {
          border-color: #07583c !important;
          box-shadow: 0 0 0 3px rgba(7, 88, 60, 0.15) !important;
        }
        .farmer-login-btn {
          width: 100%;
          height: 44px;
          background-color: #07583c;
          color: #ffffff;
          font-size: 0.95rem;
          font-weight: 700;
          border-radius: 14px;
          border: none;
          cursor: pointer;
          box-shadow: 0 10px 24px rgba(7, 88, 60, 0.35);
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 0.5rem;
          transition: all 0.2s ease;
        }
        .farmer-login-btn:hover:not(:disabled) {
          background-color: #064b33;
          box-shadow: 0 12px 28px rgba(7, 88, 60, 0.45);
          transform: translateY(-1px);
        }
        .farmer-login-btn:active:not(:disabled) {
          transform: translateY(0);
        }
        .farmer-login-btn:disabled {
          opacity: 0.75;
          cursor: not-allowed;
        }
        .farmer-admin-top-btn-wrapper {
          position: absolute;
          top: 1.5rem;
          right: 1.5rem;
          z-index: 50;
        }
        .farmer-admin-top-btn {
          display: inline-flex;
          align-items: center;
          gap: 0.5rem;
          background-color: #07583c;
          color: #ffffff;
          border: 1.5px solid rgba(255, 255, 255, 0.25);
          border-radius: 12px;
          padding: 0.55rem 1rem;
          font-size: 0.85rem;
          font-weight: 700;
          cursor: pointer;
          box-shadow: 0 4px 14px rgba(0, 0, 0, 0.25);
          transition: all 0.2s ease;
          letter-spacing: -0.01em;
          outline: none;
        }
        .farmer-admin-top-btn:hover {
          background-color: #064b33;
          border-color: rgba(255, 255, 255, 0.45);
          box-shadow: 0 6px 18px rgba(7, 88, 60, 0.45);
          transform: translateY(-1px);
        }
        .farmer-admin-top-btn:active {
          transform: translateY(0);
        }
        .farmer-admin-top-btn:focus-visible {
          box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.4), 0 4px 14px rgba(0, 0, 0, 0.25);
        }
        .farmer-create-account-btn {
          width: 100%;
          height: 44px;
          background-color: #ffffff;
          color: #07583c;
          font-size: 0.95rem;
          font-weight: 700;
          border-radius: 14px;
          border: 1.5px solid #07583c;
          cursor: pointer;
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 0.55rem;
          transition: all 0.2s ease;
          box-shadow: 0 2px 6px rgba(0, 0, 0, 0.05);
          box-sizing: border-box;
          outline: none;
        }
        .farmer-create-account-btn:hover {
          background-color: #07583c;
          color: #ffffff;
          box-shadow: 0 8px 20px rgba(7, 88, 60, 0.25);
          transform: translateY(-1px);
        }
        .farmer-create-account-btn:active {
          transform: translateY(0);
        }
        .farmer-create-account-btn:focus-visible {
          box-shadow: 0 0 0 3px rgba(7, 88, 60, 0.25);
        }
        .farmer-auth-tabs {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 0.35rem;
          background-color: rgba(7, 88, 60, 0.1);
          padding: 0.25rem;
          border-radius: 12px;
          margin-bottom: 1rem;
        }
        .farmer-auth-tab {
          height: 34px;
          border: none;
          border-radius: 9px;
          font-size: 0.8rem;
          font-weight: 700;
          cursor: pointer;
          color: #07583c;
          background: transparent;
          transition: all 0.18s ease;
        }
        .farmer-auth-tab.active {
          background-color: #ffffff;
          color: #07583c;
          box-shadow: 0 2px 6px rgba(7, 88, 60, 0.16);
        }
        .login-otp-box {
          flex: 1;
          max-width: 44px;
          min-width: 34px;
          height: 46px;
          text-align: center;
          font-size: 1.2rem;
          font-weight: 700;
          color: #07583c;
          background-color: #ffffff;
          border: 1.5px solid #bdc6bc;
          border-radius: 12px;
          outline: none;
          transition: all 0.2s ease;
          box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
          box-sizing: border-box;
        }
        .login-otp-box:focus {
          border-color: #07583c !important;
          box-shadow: 0 0 0 3px rgba(7, 88, 60, 0.2) !important;
          transform: translateY(-1px);
        }
        @media (max-width: 840px) {
          .farmer-admin-top-btn-wrapper {
            top: 1rem !important;
            right: 1rem !important;
          }
          .farmer-split-card {
            flex-direction: column !important;
            max-width: 440px !important;
            border-radius: 24px !important;
          }
          .farmer-split-left {
            padding: 2rem 1.75rem !important;
          }
          .farmer-split-right {
            padding: 2rem 1.75rem !important;
          }
        }
        @media (max-width: 480px) {
          .farmer-admin-top-btn-wrapper {
            top: 0.75rem !important;
            right: 0.75rem !important;
          }
          .farmer-admin-top-btn {
            padding: 0.45rem 0.8rem !important;
            font-size: 0.785rem !important;
            gap: 0.4rem !important;
          }
          .farmer-split-wrapper {
            padding: 1rem 0.75rem !important;
          }
          .farmer-split-card {
            border-radius: 20px !important;
          }
          .farmer-split-left {
            padding: 1.75rem 1.25rem !important;
          }
          .farmer-split-right {
            padding: 1.5rem 1.25rem !important;
          }
        }
      `}</style>

      <div className="login-background"></div>

      <div className="farmer-split-wrapper">
        {/* Top-Right Compact Admin Login Button */}
        <div className="farmer-admin-top-btn-wrapper">
          <button
            type="button"
            onClick={onSwitchToAdmin}
            id="admin-portal-link"
            data-route="/admin/login"
            className="farmer-admin-top-btn"
            title="System Administrator Portal (/admin/login)"
            aria-label="Admin Login"
          >
            {/* Shield Icon */}
            <svg
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
            </svg>
            <span>Admin Login</span>
          </button>
        </div>
        <div className="farmer-split-card screen-enter">
          
          {/* Left Panel (50% width): Indian Paddy Farmer Sunrise Background with Subtle Dark-Green Overlay */}
          <div
            className="farmer-split-left"
            style={{
              backgroundImage: `linear-gradient(rgba(7, 88, 60, 0.72), rgba(7, 88, 60, 0.82)), url("${sunriseBg}")`,
              backgroundSize: 'cover',
              backgroundPosition: 'center',
              backgroundRepeat: 'no-repeat',
            }}
          >
            {/* Paddy Sprout Logo matching reference */}
            <div style={{ marginBottom: '1.25rem', filter: 'drop-shadow(0 2px 4px rgba(0, 0, 0, 0.3))' }}>
              <svg width="36" height="42" viewBox="0 0 42 48" fill="none" xmlns="http://www.w3.org/2000/svg">
                {/* Sprout canopy arches */}
                <path
                  d="M7 20C6 13 13 8 21 11C29 8 36 13 35 20C30 20 26 17 21 15C16 17 12 20 7 20Z"
                  stroke="#f59e0b"
                  strokeWidth="3.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
                {/* Sprout center vertical stem */}
                <path
                  d="M21 15V43"
                  stroke="#f59e0b"
                  strokeWidth="3.2"
                  strokeLinecap="round"
                />
              </svg>
            </div>

            {/* Left Heading */}
            <h1
              style={{
                fontSize: '2rem',
                fontWeight: 800,
                lineHeight: 1.18,
                color: '#ffffff',
                margin: '0 0 1rem 0',
                letterSpacing: '-0.02em',
                fontFamily: 'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
                textShadow: '0 2px 6px rgba(0, 0, 0, 0.45)',
              }}
            >
              Your Paddy Farming<br />Assistant
            </h1>

            {/* Left Description */}
            <p
              style={{
                fontSize: '0.925rem',
                lineHeight: 1.5,
                color: 'rgba(255, 255, 255, 0.95)',
                margin: 0,
                fontWeight: 400,
                maxWidth: '340px',
                textShadow: '0 1px 4px rgba(0, 0, 0, 0.4)',
              }}
            >
              Check your paddy leaves, watch your field's health, and get simple advice to protect your crop.
            </p>
          </div>

          {/* Right Panel (50% width): Light Grey-Green Form */}
          <div className="farmer-split-right">
            <div style={{ width: '100%', maxWidth: '340px' }}>
              
              {/* Accessible Contract Element */}
              <span style={{ position: 'absolute', width: '1px', height: '1px', padding: 0, margin: '-1px', overflow: 'hidden', clip: 'rect(0, 0, 0, 0)', whiteSpace: 'nowrap', border: 0 }}>
                Farmer Sign In
              </span>

              {/* Right Panel Heading */}
              <h2
                style={{
                  fontSize: '1.75rem',
                  fontWeight: 800,
                  color: '#07583c',
                  textAlign: 'center',
                  margin: '0 0 0.35rem 0',
                  letterSpacing: '-0.02em',
                }}
              >
                Paddy Farming Assistant
              </h2>

              {/* Right Panel Subtitle */}
              <p
                style={{
                  fontSize: '0.875rem',
                  fontWeight: 700,
                  color: '#07583c',
                  textAlign: 'center',
                  margin: '0 0 0.9rem 0',
                }}
              >
                Sign in to continue
              </p>

              {/* Auth Method Tabs */}
              <div className="farmer-auth-tabs" role="tablist" aria-label="Farmer sign-in method">
                <button
                  type="button"
                  id="tab-login-password"
                  role="tab"
                  aria-selected={loginMethod === 'password'}
                  className={`farmer-auth-tab ${loginMethod === 'password' ? 'active' : ''}`}
                  onClick={() => handleSwitchMethod('password')}
                  disabled={isLoading}
                >
                  Password
                </button>
                <button
                  type="button"
                  id="tab-login-otp"
                  role="tab"
                  aria-selected={loginMethod === 'otp'}
                  className={`farmer-auth-tab ${loginMethod === 'otp' ? 'active' : ''}`}
                  onClick={() => handleSwitchMethod('otp')}
                  disabled={isLoading}
                >
                  Login with OTP
                </button>
              </div>

              {/* Error Notice */}
              {error && (
                <div
                  style={{
                    backgroundColor: 'rgba(220, 38, 38, 0.12)',
                    border: '1px solid rgba(220, 38, 38, 0.35)',
                    color: '#991b1b',
                    padding: '0.75rem 1rem',
                    borderRadius: '12px',
                    marginBottom: '1rem',
                    fontSize: '0.85rem',
                    lineHeight: '1.4',
                    fontWeight: 500,
                  }}
                >
                  {error}
                </div>
              )}

              {/* Success / Info Notice */}
              {infoNotice && (
                <div
                  style={{
                    backgroundColor: 'rgba(6, 95, 70, 0.12)',
                    border: '1px solid rgba(6, 95, 70, 0.35)',
                    color: '#065f46',
                    padding: '0.65rem 0.9rem',
                    borderRadius: '12px',
                    marginBottom: '1rem',
                    fontSize: '0.825rem',
                    lineHeight: '1.4',
                    fontWeight: 600,
                  }}
                >
                  {infoNotice}
                </div>
              )}

              {/* Form: Password Mode */}
              {loginMethod === 'password' && (
              <form onSubmit={handleSubmit}>
                {/* 1. Mobile Number with User Icon */}
                <div style={{ marginBottom: '1rem' }}>
                  <label
                    htmlFor="farmer-mobile"
                    style={{
                      display: 'block',
                      fontSize: '0.875rem',
                      fontWeight: 700,
                      color: '#07583c',
                      marginBottom: '0.45rem',
                    }}
                  >
                    Mobile Number
                  </label>
                  <div style={{ position: 'relative', width: '100%' }}>
                    {/* User Silhouette Icon */}
                    <div
                      style={{
                        position: 'absolute',
                        left: '1rem',
                        top: '50%',
                        transform: 'translateY(-50%)',
                        display: 'flex',
                        alignItems: 'center',
                        pointerEvents: 'none',
                        color: '#4b6354',
                      }}
                    >
                      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
                        <circle cx="12" cy="7" r="4" />
                      </svg>
                    </div>

                    <input
                      type="tel"
                      id="farmer-mobile"
                      value={mobileNumber}
                      onChange={(e) => setMobileNumber(e.target.value)}
                      placeholder="Enter your mobile number"
                      required
                      disabled={isLoading}
                      autoComplete="tel"
                      className="farmer-input-field"
                      style={{ paddingLeft: '2.75rem', paddingRight: '1rem' }}
                    />
                  </div>
                </div>

                {/* 2. Password with Lock Icon & Green Eye Icon */}
                <div style={{ marginBottom: '1rem' }}>
                  <label
                    htmlFor="farmer-password"
                    style={{
                      display: 'block',
                      fontSize: '0.875rem',
                      fontWeight: 700,
                      color: '#07583c',
                      marginBottom: '0.45rem',
                    }}
                  >
                    Password
                  </label>
                  <div style={{ position: 'relative', width: '100%' }}>
                    {/* Padlock Icon */}
                    <div
                      style={{
                        position: 'absolute',
                        left: '1rem',
                        top: '50%',
                        transform: 'translateY(-50%)',
                        display: 'flex',
                        alignItems: 'center',
                        pointerEvents: 'none',
                        color: '#4b6354',
                      }}
                    >
                      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
                        <path d="M7 11V7a5 5 0 0 1 10 0v4" />
                      </svg>
                    </div>

                    <input
                      type={showPassword ? 'text' : 'password'}
                      id="farmer-password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Enter your password"
                      required
                      disabled={isLoading}
                      autoComplete="current-password"
                      className="farmer-input-field"
                      style={{
                        paddingLeft: '2.75rem',
                        paddingRight: '2.75rem',
                        borderColor: '#07583c', // Distinctive dark green border matching active state in reference
                      }}
                    />

                    {/* 3. Green Eye Icon (Toggle visibility) */}
                    <button
                      type="button"
                      id="toggle-farmer-password"
                      onClick={() => setShowPassword((prev) => !prev)}
                      aria-label={showPassword ? 'Hide password' : 'Show password'}
                      title={showPassword ? 'Hide password' : 'Show password'}
                      style={{
                        position: 'absolute',
                        right: '0.75rem',
                        top: '50%',
                        transform: 'translateY(-50%)',
                        background: 'none',
                        border: 'none',
                        cursor: 'pointer',
                        padding: '0.25rem',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        color: '#10b981',
                      }}
                    >
                      {showPassword ? (
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#10b981" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                          <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                          <circle cx="12" cy="12" r="3" />
                        </svg>
                      ) : (
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#10b981" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                          <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24" />
                          <line x1="1" y1="1" x2="23" y2="23" />
                        </svg>
                      )}
                    </button>
                  </div>
                </div>

                {/* 4. Remember me checkbox & Forgot Password Link */}
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    marginTop: '0.85rem',
                    marginBottom: '1.2rem',
                    width: '100%',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                    <input
                      type="checkbox"
                      id="farmer-remember"
                      checked={rememberMe}
                      onChange={(e) => setRememberMe(e.target.checked)}
                      disabled={isLoading}
                      style={{
                        width: '16px',
                        height: '16px',
                        cursor: 'pointer',
                        accentColor: '#07583c',
                        borderRadius: '4px',
                      }}
                    />
                    <label
                      htmlFor="farmer-remember"
                      style={{
                        fontSize: '0.875rem',
                        color: '#07583c',
                        fontWeight: 600,
                        cursor: 'pointer',
                        userSelect: 'none',
                      }}
                    >
                      Remember me
                    </label>
                  </div>

                  <button
                    type="button"
                    id="farmer-forgot-password-btn"
                    onClick={onForgotPassword}
                    style={{
                      background: 'none',
                      border: 'none',
                      color: '#07583c',
                      fontSize: '0.825rem',
                      fontWeight: 700,
                      cursor: 'pointer',
                      padding: 0,
                      textDecoration: 'none',
                      transition: 'color 0.2s ease',
                    }}
                    onMouseEnter={(e) => { e.currentTarget.style.color = '#064b33'; e.currentTarget.style.textDecoration = 'underline'; }}
                    onMouseLeave={(e) => { e.currentTarget.style.color = '#07583c'; e.currentTarget.style.textDecoration = 'none'; }}
                  >
                    Forgot Password?
                  </button>
                </div>

                {/* 5. Dark green Login button with rounded corners and shadow */}
                <button
                  type="submit"
                  className="farmer-login-btn"
                  disabled={isLoading}
                >
                  {isLoading ? (
                    <>
                      <span className="spinner" style={{ width: '16px', height: '16px', borderTopColor: '#ffffff' }}></span>
                      Signing In...
                    </>
                  ) : (
                    'Login'
                  )}
                </button>
              </form>
              )}

              {/* Form: Passwordless OTP Mode */}
              {loginMethod === 'otp' && otpStep === 'mobile' && (
                <form onSubmit={handleRequestLoginOtp}>
                  <div style={{ marginBottom: '0.85rem' }}>
                    <label
                      htmlFor="farmer-otp-mobile"
                      style={{
                        display: 'block',
                        fontSize: '0.875rem',
                        fontWeight: 700,
                        color: '#07583c',
                        marginBottom: '0.45rem',
                      }}
                    >
                      Registered Mobile Number
                    </label>
                    <div style={{ position: 'relative', width: '100%' }}>
                      <div
                        style={{
                          position: 'absolute',
                          left: '1rem',
                          top: '50%',
                          transform: 'translateY(-50%)',
                          display: 'flex',
                          alignItems: 'center',
                          pointerEvents: 'none',
                          color: '#4b6354',
                        }}
                      >
                        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                          <path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z" />
                        </svg>
                      </div>

                      <input
                        type="tel"
                        id="farmer-otp-mobile"
                        value={mobileNumber}
                        onChange={(e) => setMobileNumber(e.target.value)}
                        placeholder="e.g. 9876543210"
                        required
                        disabled={isLoading}
                        autoComplete="tel"
                        className="farmer-input-field"
                        style={{ paddingLeft: '2.75rem', paddingRight: '1rem' }}
                      />
                    </div>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem', marginBottom: '0.85rem' }}>
                    <label
                      htmlFor="farmer-otp-sms-language"
                      style={{ fontSize: '0.8rem', fontWeight: 700, color: '#07583c', whiteSpace: 'nowrap' }}
                    >
                      SMS Language
                    </label>
                    <select
                      id="farmer-otp-sms-language"
                      value={otpSmsLanguage}
                      onChange={(e) => setOtpSmsLanguage(setPreferredSmsLanguage(e.target.value))}
                      disabled={isLoading}
                      style={{
                        flex: 1,
                        maxWidth: '190px',
                        height: '36px',
                        borderRadius: '10px',
                        border: '1.5px solid #bdc6bc',
                        backgroundColor: '#ffffff',
                        color: '#07583c',
                        fontSize: '0.825rem',
                        fontWeight: 600,
                        padding: '0 0.65rem',
                        outline: 'none',
                        cursor: 'pointer',
                      }}
                    >
                      {SMS_LANGUAGE_OPTIONS.map((opt) => (
                        <option key={opt.code} value={opt.code}>
                          {opt.label === opt.nativeLabel ? opt.label : `${opt.label} (${opt.nativeLabel})`}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '1.1rem' }}>
                    <input
                      type="checkbox"
                      id="farmer-otp-remember"
                      checked={rememberMe}
                      onChange={(e) => setRememberMe(e.target.checked)}
                      disabled={isLoading}
                      style={{ width: '16px', height: '16px', cursor: 'pointer', accentColor: '#07583c' }}
                    />
                    <label
                      htmlFor="farmer-otp-remember"
                      style={{ fontSize: '0.875rem', color: '#07583c', fontWeight: 600, cursor: 'pointer', userSelect: 'none' }}
                    >
                      Remember me
                    </label>
                  </div>

                  <button
                    type="submit"
                    id="farmer-send-login-otp-btn"
                    className="farmer-login-btn"
                    disabled={isLoading}
                  >
                    {isLoading ? (
                      <>
                        <span className="spinner" style={{ width: '16px', height: '16px', borderTopColor: '#ffffff' }}></span>
                        Sending OTP...
                      </>
                    ) : (
                      'Send Login OTP'
                    )}
                  </button>
                </form>
              )}

              {loginMethod === 'otp' && otpStep === 'verify' && (
                <form onSubmit={handleVerifyLoginOtp}>
                  <p style={{ fontSize: '0.8rem', color: '#374151', margin: '0 0 0.65rem 0', fontWeight: 600 }}>
                    Sent to {otpMaskedMobile}
                  </p>

                  {devOtpHint && (
                    <div
                      style={{
                        backgroundColor: '#fef3c7',
                        border: '1px dashed #d97706',
                        color: '#92400e',
                        padding: '0.45rem 0.75rem',
                        borderRadius: '10px',
                        marginBottom: '0.85rem',
                        fontSize: '0.775rem',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                      }}
                    >
                      <span><strong>Dev Code:</strong> {devOtpHint}</span>
                      <button
                        type="button"
                        onClick={() => setOtpDigits(devOtpHint.split('').slice(0, 6))}
                        style={{ background: 'none', border: 'none', color: '#b45309', fontWeight: 700, cursor: 'pointer', fontSize: '0.75rem', textDecoration: 'underline' }}
                      >
                        Auto-Fill
                      </button>
                    </div>
                  )}

                  <div style={{ marginBottom: '0.9rem' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                      <span style={{ fontSize: '0.8rem', fontWeight: 700, color: '#07583c' }}>6-Digit Login OTP</span>
                      <span style={{ fontSize: '0.75rem', color: otpExpiresIn <= 60 ? '#dc2626' : '#4b6354', fontWeight: 600 }}>
                        Expires in {formatTimer(otpExpiresIn)}
                      </span>
                    </div>

                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.35rem' }} onPaste={handleOtpPaste}>
                      {otpDigits.map((digit, idx) => (
                        <input
                          key={idx}
                          id={`login-otp-digit-${idx}`}
                          ref={(el) => (otpInputRefs.current[idx] = el)}
                          type="text"
                          inputMode="numeric"
                          maxLength={1}
                          value={digit}
                          onChange={(e) => handleOtpDigitChange(idx, e.target.value)}
                          onKeyDown={(e) => handleOtpKeyDown(idx, e)}
                          disabled={isLoading}
                          className="login-otp-box"
                          autoComplete={idx === 0 ? 'one-time-code' : 'off'}
                        />
                      ))}
                    </div>
                  </div>

                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', fontSize: '0.8rem' }}>
                    <button
                      type="button"
                      id="login-otp-change-number-btn"
                      onClick={() => {
                        setOtpStep('mobile');
                        setError('');
                        setInfoNotice('');
                      }}
                      style={{ background: 'none', border: 'none', color: '#4b6354', cursor: 'pointer', padding: 0, textDecoration: 'underline', fontWeight: 600 }}
                    >
                      Change Number
                    </button>

                    <button
                      type="button"
                      id="login-otp-resend-btn"
                      onClick={handleResendLoginOtp}
                      disabled={otpCooldown > 0 || isLoading}
                      style={{
                        background: 'none',
                        border: 'none',
                        color: otpCooldown > 0 ? '#6b7280' : '#07583c',
                        cursor: otpCooldown > 0 ? 'not-allowed' : 'pointer',
                        padding: 0,
                        fontWeight: 700,
                      }}
                    >
                      {otpCooldown > 0 ? `Resend in ${otpCooldown}s` : 'Resend OTP'}
                    </button>
                  </div>

                  <button
                    type="submit"
                    id="farmer-verify-login-otp-btn"
                    className="farmer-login-btn"
                    disabled={isLoading}
                  >
                    {isLoading ? (
                      <>
                        <span className="spinner" style={{ width: '16px', height: '16px', borderTopColor: '#ffffff' }}></span>
                        Verifying...
                      </>
                    ) : (
                      'Verify & Login'
                    )}
                  </button>
                </form>
              )}

              {/* 6. Clean Registration Divider & Action */}
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.75rem',
                  marginTop: '1.15rem',
                  marginBottom: '0.85rem',
                  width: '100%',
                }}
              >
                <span style={{ flex: 1, height: '1px', backgroundColor: 'rgba(7, 88, 60, 0.18)' }} />
                <span
                  style={{
                    fontSize: '0.76rem',
                    color: '#4b6354',
                    fontWeight: 600,
                    letterSpacing: '0.02em',
                    whiteSpace: 'nowrap',
                  }}
                >
                  New farmer?
                </span>
                <span style={{ flex: 1, height: '1px', backgroundColor: 'rgba(7, 88, 60, 0.18)' }} />
              </div>

              <button
                type="button"
                onClick={onSwitchToRegister}
                id="farmer-register-btn"
                className="farmer-create-account-btn"
              >
                <svg
                  width="17"
                  height="17"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
                  <circle cx="8.5" cy="7" r="4" />
                  <line x1="20" y1="8" x2="20" y2="14" />
                  <line x1="23" y1="11" x2="17" y2="11" />
                </svg>
                <span>Create Farmer Account</span>
              </button>

            </div>
          </div>

        </div>
      </div>
    </>
  );
};

export default FarmerLogin;

