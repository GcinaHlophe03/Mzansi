import React, { useCallback, useEffect, useRef, useState } from 'react'
import { TaskChooseOrganization, TaskResetPassword, TaskSetupMFA, useAuth, useClerk, useSignIn, useSignUp } from '@clerk/react'
import { X } from 'lucide-react'
import { request } from './api'

const clerkError = error => error.errors?.[0]?.longMessage || error.errors?.[0]?.message || error.longMessage || error.message || 'Authentication could not be completed.'

async function checked(operation) {
  const { error } = await operation
  if (error) throw error
}

export function useClerkSession() {
  const { isLoaded, isSignedIn, userId, getToken, signOut } = useAuth()
  const [profile, setProfile] = useState(null)
  const [problem, setProblem] = useState(null)
  const tokenReader = useRef(getToken)
  useEffect(() => { tokenReader.current = getToken }, [getToken])

  const authenticated = useCallback(async (path, options = {}) => {
    const token = await tokenReader.current()
    if (!token) throw new Error('Sign in to continue.')
    return request(path, { ...options, token })
  }, [])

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
  const [retryUntil, setRetryUntil] = useState(() => Date.now() + error.retryAfter * 1000)
  const [now, setNow] = useState(Date.now)
  useEffect(() => { dialog.current.showModal() }, [])
  useEffect(() => {
    if (!(retryUntil > Date.now())) return
    const timer = window.setInterval(() => {
      const time = Date.now()
      setNow(time)
      if (time >= retryUntil) window.clearInterval(timer)
    }, 1000)
    return () => window.clearInterval(timer)
  }, [retryUntil])
  const remaining = Math.max(0, Math.ceil((retryUntil - now) / 1000)) || 0
  const wait = Math.ceil(remaining / 60)
  const needsPassword = error.status === 409
  return <dialog ref={dialog} onCancel={event => event.preventDefault()}>
    <h2>Connect your Mzansi account</h2><p>{error.message}</p>
    <form onSubmit={async event => {
      event.preventDefault()
      if (remaining || busy) return
      const password = new FormData(event.currentTarget).get('password')
      setBusy(true); setFeedback('')
      try { await connect(password) } catch (failure) {
        setFeedback(failure.message)
        if (failure.status === 429 && failure.retryAfter > 0) {
          const time = Date.now()
          setNow(time)
          setRetryUntil(time + failure.retryAfter * 1000)
        }
      } finally { setBusy(false) }
    }}>
      {needsPassword && <label>Existing Mzansi password<input name="password" type="password" required autoComplete="current-password"/></label>}
      {feedback && <p role="alert">{feedback}</p>}
      {remaining > 0 && <p role="status">You can retry in {wait} {wait === 1 ? 'minute' : 'minutes'}.</p>}
      <button className="button dark" disabled={busy || remaining > 0}>{needsPassword ? 'Connect account' : 'Try again'}</button>
      <button className="text-link" type="button" disabled={busy} onClick={() => logout()}>Sign out</button>
    </form>
  </dialog>
}

export function ClerkDialog({ mode, setMode, close, onLogin }) {
  const dialog = useRef(null)
  const { signUp, fetchStatus: signupStatus } = useSignUp()
  const { signIn, fetchStatus: signinStatus } = useSignIn()
  const [business, setBusiness] = useState(mode === 'business-register')
  const [step, setStep] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const register = mode === 'register' || mode === 'business-register'
  const reset = mode === 'reset'
  useEffect(() => { dialog.current.showModal() }, [])

  async function activate(attempt) {
    if (attempt.status !== 'complete') {
      throw new Error('Another verification step is required. Check the sign-in methods enabled for this account.')
    }
    await checked(attempt.finalize({
      navigate: ({ decorateUrl, session }) => {
        if (session?.currentTask) {
          window.location.assign(decorateUrl('/account/tasks/'))
          return
        }
        onLogin(null, business, decorateUrl)
      },
    }))
  }

  async function finishSignIn() {
    if (['needs_second_factor', 'needs_client_trust'].includes(signIn.status)
        && signIn.supportedSecondFactors?.some(factor => factor.strategy === 'email_code')) {
      await checked(signIn.mfa.sendEmailCode())
      setStep('sign-in-email')
      return
    }
    await activate(signIn)
  }

  async function submit(event) {
    event.preventDefault()
    const values = Object.fromEntries(new FormData(event.currentTarget))
    setError(''); setBusy(true)
    try {
      if (step === 'email') {
        await checked(signUp.verifications.verifyEmailCode({ code: values.code }))
        await activate(signUp)
      } else if (step === 'sign-in-email') {
        await checked(signIn.mfa.verifyEmailCode({ code: values.code }))
        await activate(signIn)
      } else if (step === 'reset-code') {
        await checked(signIn.resetPasswordEmailCode.verifyCode({ code: values.code }))
        setStep('new-password')
      } else if (step === 'new-password') {
        await checked(signIn.resetPasswordEmailCode.submitPassword({
          password: values.password, signOutOfOtherSessions: true,
        }))
        await finishSignIn()
      } else if (register) {
        await checked(signUp.password({
          emailAddress: values.email, password: values.password,
          firstName: values.first_name || undefined, lastName: values.last_name || undefined,
        }))
        if (signUp.status === 'complete') await activate(signUp)
        else {
          await checked(signUp.verifications.sendEmailCode())
          setStep('email')
        }
      } else if (reset) {
        await checked(signIn.create({ identifier: values.email }))
        await checked(signIn.resetPasswordEmailCode.sendCode())
        setStep('reset-code')
      } else {
        await checked(signIn.password({ emailAddress: values.email, password: values.password }))
        await finishSignIn()
      }
    } catch (failure) { setError(clerkError(failure)) } finally { setBusy(false) }
  }

  return <dialog ref={dialog} onCancel={close}>
    <div className="dialog-top"><strong>Mzansi</strong><button className="icon-button" aria-label="Close" type="button" onClick={close}><X size={20}/></button></div>
    <h2>{step === 'email' || step === 'sign-in-email' ? 'Confirm your email' : register ? 'Create your account' : reset ? 'Reset your password' : 'Welcome back'}</h2>
    {step && step !== 'new-password' && <p>Enter the code sent to your email address.</p>}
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
      {step && step !== 'new-password' && <label>Verification code<input name="code" required inputMode="numeric" autoComplete="one-time-code"/></label>}
      {(!step && !reset || step === 'new-password') && <label>{step === 'new-password' ? 'New password' : 'Password'}
        <input name="password" type="password" required autoComplete={register || reset ? 'new-password' : 'current-password'}/></label>}
      {!step && register && <><div id="clerk-captcha"/><p>By creating an account you agree to the <a className="text-link" href="/terms/" target="_blank" rel="noreferrer">Terms</a>. Read our <a className="text-link" href="/privacy/" target="_blank" rel="noreferrer">Privacy policy</a>.</p></>}
      {error && <p role="alert" className="notice">{error}</p>}
      <button className="button dark" disabled={busy || !signIn || !signUp || signinStatus === 'fetching' || signupStatus === 'fetching'}>
        {step === 'email' || step === 'sign-in-email' ? 'Verify email' : step === 'reset-code' ? 'Verify reset code' : step === 'new-password' ? 'Save new password' : register ? 'Create account' : reset ? 'Send reset code' : 'Sign in'}
      </button>
    </form>
    {step === 'email' && <button className="text-link" disabled={busy} onClick={async () => {
      setBusy(true); setError('')
      try { await checked(signUp.verifications.sendEmailCode()) }
      catch (failure) { setError(clerkError(failure)) } finally { setBusy(false) }
    }}>Resend code</button>}
    <button className="text-link" disabled={busy} onClick={() => { setError(''); setStep(''); setMode(mode === 'login' ? 'register' : 'login') }}>
      {mode === 'login' ? 'Create an account' : 'Back to sign in'}
    </button>
    {!step && mode === 'login' && <button className="text-link reset-link" type="button" onClick={() => { setError(''); setMode('reset') }}>Forgot password?</button>}
  </dialog>
}


export function ClerkTasks() {
  const clerk = useClerk()
  const { isLoaded } = useAuth({ treatPendingAsSignedOut: false })
  if (!isLoaded) return <main className="container main"><p role="status">Loading account…</p></main>
  const Task = {
    'choose-organization': TaskChooseOrganization,
    'reset-password': TaskResetPassword,
    'setup-mfa': TaskSetupMFA,
  }[clerk.session?.currentTask?.key]
  return <main className="container main">{Task
    ? <Task redirectUrlComplete="/" />
    : <a className="text-link" href="/">Return to Mzansi</a>}</main>
}
