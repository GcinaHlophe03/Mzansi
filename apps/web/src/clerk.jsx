import React, { useCallback, useEffect, useRef, useState } from 'react'
import { useAuth, useSignIn, useSignUp } from '@clerk/clerk-react'
import { X } from 'lucide-react'
import { request } from './api'

const clerkError = error => error.errors?.[0]?.longMessage || error.errors?.[0]?.message || error.message

export function useClerkSession() {
  const { isLoaded, isSignedIn, userId, getToken, signOut } = useAuth()
  const [profile, setProfile] = useState(null)
  const [problem, setProblem] = useState(null)

  const authenticated = useCallback(async (path, options = {}) => {
    const token = await getToken()
    if (!token) throw new Error('Sign in to continue.')
    return request(path, { ...options, token })
  }, [getToken])

  const connect = useCallback(async (password, signal) => {
    const user = await authenticated('/auth/clerk/link/', {
      method: 'POST',
      body: password ? { legacy_password: password } : {},
      signal,
    })
    if (!signal?.aborted) { setProfile({ id: userId, user }); setProblem(null) }
    return user
  }, [authenticated, userId])

  useEffect(() => {
    setProfile(null); setProblem(null)
    if (!isLoaded || !isSignedIn) return
    const controller = new AbortController()
    connect(undefined, controller.signal).catch(error => {
      if (!controller.signal.aborted) setProblem(error)
    })
    return () => controller.abort()
  }, [isLoaded, isSignedIn, connect])

  return {
    session: isSignedIn && profile?.id === userId ? { user: profile.user } : null,
    authenticated,
    logout: signOut,
    connect,
    problem,
    checking: !isLoaded || (isSignedIn && !profile && !problem),
  }
}

export function ClerkLinkDialog({ error, connect, logout }) {
  const dialog = useRef(null)
  const [feedback, setFeedback] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => { dialog.current.showModal() }, [])
  const needsPassword = error.status === 409
  return <dialog ref={dialog} onCancel={event => event.preventDefault()}>
    <h2>Connect your Mzansi account</h2><p>{error.message}</p>
    <form onSubmit={async event => {
      event.preventDefault()
      const password = new FormData(event.currentTarget).get('password')
      setBusy(true); setFeedback('')
      try { await connect(password) } catch (failure) { setFeedback(failure.message) } finally { setBusy(false) }
    }}>
      {needsPassword && <label>Existing Mzansi password<input name="password" type="password" required autoComplete="current-password"/></label>}
      {feedback && <p role="alert">{feedback}</p>}
      <button className="button dark" disabled={busy}>{needsPassword ? 'Connect account' : 'Try again'}</button>
      <button className="text-link" type="button" disabled={busy} onClick={() => logout()}>Sign out</button>
    </form>
  </dialog>
}

export function ClerkDialog({ mode, setMode, close, onLogin }) {
  const dialog = useRef(null)
  const signup = useSignUp()
  const signin = useSignIn()
  const [business, setBusiness] = useState(mode === 'business-register')
  const [step, setStep] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const register = mode === 'register' || mode === 'business-register'
  const reset = mode === 'reset'
  useEffect(() => { dialog.current.showModal() }, [])

  async function activate(result, setActive) {
    if (result.status !== 'complete' || !result.createdSessionId) {
      throw new Error('Another verification step is required. Check the sign-in methods enabled for this account.')
    }
    await setActive({ session: result.createdSessionId })
    onLogin(null, business)
  }

  async function submit(event) {
    event.preventDefault()
    const values = Object.fromEntries(new FormData(event.currentTarget))
    setError(''); setBusy(true)
    try {
      if (step === 'email') {
        const result = await signup.signUp.attemptEmailAddressVerification({ code: values.code })
        await activate(result, signup.setActive)
      } else if (step === 'reset') {
        const result = await signin.signIn.attemptFirstFactor({
          strategy: 'reset_password_email_code', code: values.code, password: values.password,
        })
        await activate(result, signin.setActive)
      } else if (register) {
        await signup.signUp.create({
          emailAddress: values.email, password: values.password,
          firstName: values.first_name || undefined, lastName: values.last_name || undefined,
        })
        await signup.signUp.prepareEmailAddressVerification({ strategy: 'email_code' })
        setStep('email')
      } else if (reset) {
        await signin.signIn.create({ strategy: 'reset_password_email_code', identifier: values.email })
        setStep('reset')
      } else {
        const result = await signin.signIn.create({ identifier: values.email, password: values.password })
        await activate(result, signin.setActive)
      }
    } catch (failure) { setError(clerkError(failure)) } finally { setBusy(false) }
  }

  return <dialog ref={dialog} onCancel={close}>
    <div className="dialog-top"><strong>Mzansi</strong><button className="icon-button" aria-label="Close" type="button" onClick={close}><X size={20}/></button></div>
    <h2>{step === 'email' ? 'Confirm your email' : register ? 'Create your account' : reset ? 'Reset your password' : 'Welcome back'}</h2>
    {step && <p>Enter the code sent to your email address.</p>}
    <form onSubmit={submit} key={step || mode}>
      {!step && register && <>
        <fieldset className="account-type"><legend>Account type</legend>
          <label><input type="radio" checked={!business} onChange={() => setBusiness(false)}/> Personal</label>
          <label><input type="radio" checked={business} onChange={() => setBusiness(true)}/> Business</label>
        </fieldset>
        <label>First name<input name="first_name" autoComplete="given-name"/></label>
        <label>Last name<input name="last_name" autoComplete="family-name"/></label>
      </>}
      {!step && <label>Email<input name="email" type="email" required autoComplete="email"/></label>}
      {step && <label>Verification code<input name="code" required inputMode="numeric" autoComplete="one-time-code"/></label>}
      {(!step && !reset || step === 'reset') && <label>{step === 'reset' ? 'New password' : 'Password'}
        <input name="password" type="password" required autoComplete={register || reset ? 'new-password' : 'current-password'}/></label>}
      {!step && register && <><div id="clerk-captcha"/><p>By creating an account you agree to the <a className="text-link" href="/terms/" target="_blank" rel="noreferrer">Terms</a>. Read our <a className="text-link" href="/privacy/" target="_blank" rel="noreferrer">Privacy policy</a>.</p></>}
      {error && <p role="alert" className="notice">{error}</p>}
      <button className="button dark" disabled={busy || !signin.isLoaded || !signup.isLoaded}>
        {step === 'email' ? 'Verify email' : step === 'reset' ? 'Save new password' : register ? 'Create account' : reset ? 'Send reset code' : 'Sign in'}
      </button>
    </form>
    {step === 'email' && <button className="text-link" disabled={busy} onClick={async () => {
      setBusy(true); setError('')
      try { await signup.signUp.prepareEmailAddressVerification({ strategy: 'email_code' }) }
      catch (failure) { setError(clerkError(failure)) } finally { setBusy(false) }
    }}>Resend code</button>}
    <button className="text-link" disabled={busy} onClick={() => { setError(''); setStep(''); setMode(mode === 'login' ? 'register' : 'login') }}>
      {mode === 'login' ? 'Create an account' : 'Back to sign in'}
    </button>
    {!step && mode === 'login' && <button className="text-link reset-link" type="button" onClick={() => { setError(''); setMode('reset') }}>Forgot password?</button>}
  </dialog>
}
