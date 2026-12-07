import { Link, useSearchParams } from 'react-router'

import { AuthLayout, RedirectIfAuthenticated, SignUpForm } from '@/features/auth'

export function SignUpPage() {
  const [searchParams] = useSearchParams()
  const next = searchParams.get('next')
  const signInPath = next ? `/sign-in?next=${encodeURIComponent(next)}` : '/sign-in'

  return (
    <RedirectIfAuthenticated>
      <AuthLayout
        title="Sign up"
        description="Create your investigator account"
        routeLabel="WORKSPACE SETUP"
        footer={
          <>
            Already have an account?{' '}
            <Link
              to={signInPath}
              className="font-medium text-white underline-offset-4 transition hover:text-emerald-300 hover:underline"
            >
              Login
            </Link>
          </>
        }
      >
        <SignUpForm />
      </AuthLayout>
    </RedirectIfAuthenticated>
  )
}
