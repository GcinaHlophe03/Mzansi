import React from 'react'

export function RegistrationTerms() {
  return <div>
    <label className="inline-check"><input type="checkbox" name="terms_accepted" required/>
      <span>I agree to the <a className="text-link" href="/terms/" target="_blank" rel="noreferrer">Terms and conditions</a>.</span>
    </label>
    <p><a className="text-link" href="/privacy/" target="_blank" rel="noreferrer">Read our privacy policy</a></p>
  </div>
}
