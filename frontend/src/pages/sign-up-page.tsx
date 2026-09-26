import { Link, useSearchParams } from 'react-router'

import { AuthLayout, RedirectIfAuthenticated, SignUpForm } from '@/features/auth'

export function SignUpPage() {
  const [searchParams] = useSearchParams()
  const next = searchParams.get('next')
  const signInPath = next ? `/sign-in?next=${encodeURIComponent(next)}` : '/sign-in'

  return (
    <RedirectIfAuthenticated>
      <AuthLayout
        title="Create your workspace"
        description="Set up an investigation workspace for your team. It takes a minute."
        footer={
          <>
            Already have an account?{' '}
            <Link
              to={signInPath}
              className="font-medium text-foreground underline-offset-4 hover:underline"
            >
              Sign in
            </Link>
          </>
        }
      >
        <SignUpForm />
      </AuthLayout>
    </RedirectIfAuthenticated>
  )
}
