import { Link, useSearchParams } from 'react-router'

import { AuthLayout, RedirectIfAuthenticated, SignInForm } from '@/features/auth'

export function SignInPage() {
  const [searchParams] = useSearchParams()
  const next = searchParams.get('next')
  const signUpPath = next ? `/sign-up?next=${encodeURIComponent(next)}` : '/sign-up'

  return (
    <RedirectIfAuthenticated>
      <AuthLayout
        title="Sign in to VAJRANEX"
        description="Welcome back. Sign in to continue to your workspace."
        footer={
          <>
            New to VAJRANEX?{' '}
            <Link
              to={signUpPath}
              className="font-medium text-foreground underline-offset-4 hover:underline"
            >
              Create an account
            </Link>
          </>
        }
      >
        <SignInForm />
      </AuthLayout>
    </RedirectIfAuthenticated>
  )
}
