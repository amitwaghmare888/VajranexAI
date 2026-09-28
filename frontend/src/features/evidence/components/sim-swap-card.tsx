import { FlaskConical, LoaderCircle } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'

import { Button } from '@/shared/ui/button'
import { showErrorToast } from '@/shared/ui/error-toast'
import { Input } from '@/shared/ui/input'
import { Label } from '@/shared/ui/label'

import { useSimulateSimSwap } from '../api'

/** Editors only: add KAVACH's simulated SIM swap events for the victim's number. */
export function SimSwapCard({ caseId }: { caseId: string }) {
  const simulate = useSimulateSimSwap(caseId)
  const [phone, setPhone] = useState('')

  function submit() {
    simulate.mutate(phone.trim(), {
      onSuccess: (items) => {
        setPhone('')
        toast.success(
          `${String(items.length)} simulated telecom events added. Run the investigation again to include them.`,
        )
      },
      onError: (error) => {
        showErrorToast('Could not simulate the events', error)
      },
    })
  }

  return (
    <section className="rounded-xl border bg-card p-5" aria-labelledby="sim-swap-title">
      <h2 id="sim-swap-title" className="text-base font-semibold">
        Telecom simulation
      </h2>
      <p className="mt-1 text-xs text-muted-foreground">
        Adds a simulated SIM swap (SIM change, device switch, location jump, OTP flood) for
        demonstration. The events are marked Simulated everywhere and are never carrier records.
      </p>
      <form
        className="mt-3 grid gap-2"
        onSubmit={(event) => {
          event.preventDefault()
          submit()
        }}
      >
        <Label htmlFor="sim-swap-phone">Victim&apos;s phone number</Label>
        <Input
          id="sim-swap-phone"
          inputMode="tel"
          autoComplete="off"
          className="font-mono"
          placeholder="+91 98123 45678"
          maxLength={32}
          value={phone}
          onChange={(event) => {
            setPhone(event.target.value)
          }}
        />
        <Button
          type="submit"
          variant="outline"
          disabled={simulate.isPending || phone.trim().length < 6}
        >
          {simulate.isPending ? (
            <LoaderCircle className="animate-spin" aria-hidden />
          ) : (
            <FlaskConical aria-hidden />
          )}
          Simulate SIM swap events
        </Button>
      </form>
    </section>
  )
}
