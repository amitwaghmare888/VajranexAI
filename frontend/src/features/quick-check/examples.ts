/** Synthetic messages to try (no real people, numbers or accounts). */
export const EXAMPLES = [
  {
    label: 'Job offer (Hinglish)',
    text: 'Congratulations! Aapka selection ho gaya hai TechNova Solutions mein, salary 45,000 per month. Interview ki zarurat nahi. Registration fee Rs 1,999 turant bhejo UPI hr.technova@okaxis pe aur WhatsApp karo +91 98765 43210.',
  },
  {
    label: 'KYC alert (Hindi)',
    text: 'प्रिय ग्राहक, आपका बैंक खाता आज बंद हो जाएगा। तुरंत KYC अपडेट करें: http://sbi-kyc-update.in/login और आए हुए OTP को साझा करें।',
  },
  { label: 'Suspicious link', text: 'hxxp://sbi-kyc-update[.]in/login' },
] as const
