import { Link, useSearchParams } from 'react-router'

import { AuthLayout, RedirectIfAuthenticated, SignInForm } from '@/features/auth'

export function SignInPage() {
  const [searchParams] = useSearchParams()
  const next = searchParams.get('next')
  const signUpPath = next ? `/sign-up?next=${encodeURIComponent(next)}` : '/sign-up'

  return (
    <RedirectIfAuthenticated>
      <AuthLayout
        title="Login"
        description="Welcome back to VajraNex"
        routeLabel="ENCRYPTED SESSION"
        footer={
          <>
            Need an account?{' '}
            <Link
              to={signUpPath}
              className="font-medium text-white underline-offset-4 transition hover:text-emerald-300 hover:underline"
            >
              Sign up
            </Link>
          </>
        }
      >
        <SignInForm />
      </AuthLayout>
    </RedirectIfAuthenticated>
  )
}
