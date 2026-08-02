"use server";

import { REDIS_WAITLIST_KEY } from "@/lib/constants";
import { getRedis, redisConfigured } from "@/lib/redis";

export type WaitlistState = {
  ok: boolean;
  message: string;
};

function validEmail(email: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
}

export async function joinWaitlist(
  _prev: WaitlistState,
  formData: FormData,
): Promise<WaitlistState> {
  const email = String(formData.get("email") || "")
    .trim()
    .toLowerCase();
  if (!validEmail(email)) {
    return { ok: false, message: "Enter a valid email address." };
  }

  const redis = getRedis();
  if (redis) {
    try {
      await redis.sadd(REDIS_WAITLIST_KEY, email);
      await redis.hset(`corridorsignal:waitlist:meta:${email}`, {
        createdAt: new Date().toISOString(),
        source: "web",
      });
    } catch {
      return {
        ok: false,
        message: "Could not save your email right now. Try again shortly.",
      };
    }
  } else {
    // No Redis in local/dev — still acknowledge so the unmanned funnel works.
    console.info("[waitlist] accepted (no Redis configured)", email);
  }

  const resendKey = process.env.RESEND_API_KEY;
  const notifyTo = process.env.WAITLIST_NOTIFY_TO;
  if (resendKey && notifyTo) {
    try {
      await fetch("https://api.resend.com/emails", {
        method: "POST",
        headers: {
          Authorization: `Bearer ${resendKey}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          from: "CorridorSignal <onboarding@resend.dev>",
          to: [notifyTo],
          subject: "CorridorSignal waitlist signup",
          text: `New waitlist email: ${email}\nRedis: ${redisConfigured() ? "yes" : "no"}`,
        }),
      });
    } catch {
      // Signup already stored; notification is best-effort.
    }
  }

  return {
    ok: true,
    message: "You're on the list. We'll email when the next brief ships.",
  };
}
