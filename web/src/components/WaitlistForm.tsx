"use client";

import { useActionState } from "react";
import { joinWaitlist, type WaitlistState } from "@/actions/waitlist";

const initial: WaitlistState = { ok: false, message: "" };

export function WaitlistForm({ id = "waitlist" }: { id?: string }) {
  const [state, action, pending] = useActionState(joinWaitlist, initial);

  return (
    <form action={action} className="waitlist-form" id={id}>
      <label htmlFor={`${id}-email`} className="sr-only">
        Email
      </label>
      <input
        id={`${id}-email`}
        name="email"
        type="email"
        required
        autoComplete="email"
        placeholder="you@business.com"
        className="waitlist-input"
      />
      <button type="submit" className="btn btn-primary" disabled={pending}>
        {pending ? "Saving…" : "Join waitlist"}
      </button>
      {state.message ? (
        <p className={`waitlist-msg ${state.ok ? "ok" : "err"}`} role="status">
          {state.message}
        </p>
      ) : null}
    </form>
  );
}
