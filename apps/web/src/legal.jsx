import React from 'react'

const legal = {
  privacy: {
    title: 'Privacy policy',
    intro: 'This policy explains how Mzansi handles information used by the business directory. It applies to browsing, personal accounts and business listings.',
    sections: [
      ['Information we use', 'We process account details, saved businesses and messages you send through Mzansi. Business submissions include public listing details and legal details used for review. Listing photos and the contact details marked public can appear in the directory.'],
      ['Why we use it', 'We use this information to provide accounts, publish approved listings, deliver conversations, protect accounts and investigate reports. We record directory activity such as profile views, saves and contact button clicks to show aggregate totals. Public contact information may be copied or indexed after publication.'],
      ['Service providers', 'Our hosting and storage providers process information to run the directory. When Clerk sign-in is enabled, Clerk processes authentication and email verification. A business you contact receives your message and may have its own privacy policy. Listing reports and their details are available to authorized Mzansi moderators. Paystack or Payfast processes membership payments on its checkout page. Mzansi receives billing references and confirmation status.'],
      ['Retention and your choices', 'You can remove favorites, edit your listing and ask for access, correction or deletion of your information. Some information may need to be kept to resolve a dispute, prevent fraud, or meet a legal obligation.'],
      ['Contact and complaints', 'Use the support details in the Contact page to make a privacy request. In South Africa, you can also lodge a complaint with the Information Regulator.'],
    ],
  },
  terms: {
    title: 'Terms and conditions',
    intro: 'These terms apply to using the Mzansi business directory and messaging service.',
    sections: [
      ['Accounts and eligibility', 'Keep your account details accurate and protect access to your account. Only create a business listing if you are authorised to represent that business.'],
      ['Business listings', 'Businesses are responsible for their claims, prices, availability, images and contact details. Use only materials you have the right to publish. Listings may be reviewed, removed, or unpublished if they are misleading or breach these terms.'],
      ['Prices and arrangements', 'The directory displays prices supplied by businesses. Confirm the final price, availability, delivery and any refund terms directly with the business before agreeing to a transaction. If you subscribe to a Mzansi business membership, the separate subscription terms apply.'],
      ['Acceptable use', 'Do not use Mzansi for scams, illegal listings, spam, harassment, impersonation, or misuse of personal information. Report a problem using the Contact page.'],
      ['Your consumer rights', 'Nothing here limits rights that applicable consumer law gives you. If you have a dispute about a business transaction, contact the business first. You can also report a misleading or unsafe listing to Mzansi.'],
    ],
  },
  'subscription-terms': {
    title: 'Business subscription terms',
    intro: 'These terms apply to optional monthly Mzansi business memberships paid by EFT or through Paystack or Payfast.',
    sections: [
      ['Manual EFT', 'Use the reference in Billing and pay once through your bank. One month of access begins when staff confirm a cleared deposit. Renew manually after expiry. Never send card details, PINs or banking passwords.'],
      ['Card price and renewal', 'Checkout shows the plan, price in South African rand and monthly billing frequency before you authorize payment. Your membership starts after we receive payment confirmation. Paystack or Payfast charges the agreed amount each month until you cancel renewal.'],
      ['Card cancellation', 'Open Billing in your business dashboard to cancel automatic renewal. Access to the paid plan continues until the end of the paid period. Check that cancellation is confirmed in Billing. Contact Mzansi if Paystack or Payfast cannot confirm the request.'],
      ['Application review', 'Selecting a paid plan starts billing after payment confirmation. Directory publication requires separate approval. You can manage your subscription while your application is under review. If your application is declined, contact Mzansi about your payment and cancel any future renewal from Billing.'],
      ['Billing questions', 'Contact Mzansi with your business name and payment reference for billing errors, duplicate charges, or refund requests. Statutory cancellation and refund rights apply.'],
    ],
  },
  guidelines: {
    title: 'Listing and messaging rules',
    intro: 'Use Mzansi to share accurate local business information and have respectful conversations.',
    sections: [
      ['Publish accurate details', 'Choose the closest category. Keep prices and contact details current, distinguish starting prices from fixed prices, and use your own authorised photos.'],
      ['Respect privacy', 'Keep identity documents, bank details, passwords and other private information out of public listings and directory chats.'],
      ['Use messages responsibly', 'Send relevant enquiries and replies. Avoid bulk or unsolicited promotion, abusive content, fraudulent offers and impersonation.'],
      ['Report a concern', 'Use the Contact page with the listing URL, a short description and suitable evidence. Leave passwords and sensitive documents out of the report.'],
    ],
  },
}

export function LegalPage({ page }) {
  if (page === 'contact') {
    const email = 'mzansimarketplace.admin@gmail.com'
    return <article className="legal-page"><h1>Contact Mzansi</h1>
      <p>For a listing issue, account request or privacy enquiry, include the affected page and a short description.</p>
      <p><a className="text-link" href={'mailto:' + email}>{email}</a></p>
    </article>
  }
  const content = legal[page]
  return <article className="legal-page">
    <h1>{content.title}</h1><p>{content.intro}</p>
    {content.sections.map(([title, text]) => <section key={title}><h2>{title}</h2><p>{text}</p></section>)}
    <a className="text-link" href="/contact/">Contact Mzansi</a>
  </article>
}
