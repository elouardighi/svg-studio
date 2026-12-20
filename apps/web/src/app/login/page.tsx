"use client";

import { motion } from "framer-motion";
import { ArrowRight, Clapperboard, Sparkles } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/stores/auth";
import { toast } from "@/stores/toast";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/input";
import { Tabs } from "@/components/ui/tabs";
import type { User } from "@/lib/types";

interface TokenResponse {
  access_token: string;
  user: User;
}

export default function LoginPage() {
  const router = useRouter();
  const setAuth = useAuthStore((s) => s.setAuth);
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    try {
      const path = mode === "login" ? "/auth/login" : "/auth/register";
      const body = mode === "login" ? { email, password } : { email, password, name };
      const res = await api.post<TokenResponse>(path, body);
      setAuth(res.access_token, res.user);
      toast.success(mode === "login" ? `Welcome back${res.user.name ? ", " + res.user.name : ""}` : "Account created");
      router.replace("/dashboard");
    } catch (err) {
      toast.error("Could not sign in", err instanceof ApiError ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden overflow-hidden border-r border-edge lg:block">
        <div className="absolute inset-0 bg-[radial-gradient(700px_500px_at_30%_20%,rgba(167,139,250,0.22),transparent_60%),radial-gradient(600px_400px_at_80%_80%,rgba(34,211,238,0.12),transparent_60%)]" />
        <svg className="absolute inset-0 h-full w-full opacity-70" viewBox="0 0 800 900" preserveAspectRatio="xMidYMid slice" aria-hidden>
          <defs>
            <linearGradient id="g1" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#b18cff" />
              <stop offset="100%" stopColor="#4fe3d0" />
            </linearGradient>
          </defs>
          <circle cx="560" cy="260" r="150" fill="url(#g1)" opacity="0.1" />
          <circle cx="560" cy="260" r="90" fill="none" stroke="url(#g1)" strokeOpacity="0.35" />
          <circle cx="560" cy="260" r="160" fill="none" stroke="url(#g1)" strokeOpacity="0.14" strokeDasharray="4 8" />
          <path d="M120 620 Q 300 540 420 640 T 720 600" fill="none" stroke="url(#g1)" strokeWidth="2" strokeOpacity="0.4" />
          <path d="M100 660 Q 300 580 430 680 T 740 640" fill="none" stroke="url(#g1)" strokeWidth="1.5" strokeOpacity="0.2" />
          <rect x="180" y="180" width="150" height="96" rx="14" fill="#0d0b16" stroke="#a78bfa" strokeOpacity="0.25" />
          <rect x="196" y="198" width="90" height="8" rx="4" fill="#a78bfa" opacity="0.5" />
          <rect x="196" y="214" width="118" height="6" rx="3" fill="#ffffff" opacity="0.12" />
          <rect x="196" y="228" width="70" height="6" rx="3" fill="#ffffff" opacity="0.12" />
          <circle cx="300" cy="258" r="6" fill="#4fe3d0" />
          {[...Array(18)].map((_, i) => (
            <circle key={i} cx={90 + ((i * 137) % 620)} cy={90 + ((i * 231) % 720)} r={i % 3 === 0 ? 2 : 1.2} fill="#fff" opacity={0.12 + (i % 4) * 0.06} />
          ))}
        </svg>
        <div className="relative flex h-full flex-col justify-between p-12">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-accent to-accent-2 text-[#120b24]">
              <Clapperboard size={18} strokeWidth={2.4} />
            </div>
            <span className="text-[15px] font-semibold tracking-tight">SVG Studio</span>
          </div>
          <div className="max-w-md">
            <motion.h1
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6 }}
              className="font-display text-[42px] leading-[1.08] tracking-tight"
            >
              Turn memories into
              <br />
              <span className="gradient-text">moving stories.</span>
            </motion.h1>
            <motion.p
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, delay: 0.1 }}
              className="mt-4 text-[14px] leading-relaxed text-muted"
            >
              AI writes the story, designs the scenes and narrates it. You stay in control:
              every frame is editable SVG, rendered locally to real video.
            </motion.p>
            <div className="mt-6 flex flex-wrap gap-2 text-[11px] text-muted">
              {["Editable SVG scenes", "Local or cloud AI", "MP4 · WebM · GIF", "Series continuity"].map((t) => (
                <span key={t} className="rounded-full border border-edge bg-white/[0.03] px-2.5 py-1">{t}</span>
              ))}
            </div>
          </div>
          <div className="flex items-center gap-2 text-[11px] text-muted">
            <Sparkles size={12} className="text-accent" /> Privacy-first: your projects stay on your machine by default.
          </div>
        </div>
      </div>

      <div className="flex items-center justify-center p-6 sm:p-10">
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="w-full max-w-sm"
        >
          <div className="mb-7 lg:hidden flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-accent to-accent-2 text-[#120b24]">
              <Clapperboard size={16} strokeWidth={2.4} />
            </div>
            <span className="text-[14px] font-semibold">SVG Studio</span>
          </div>
          <h2 className="text-[22px] font-semibold tracking-tight">
            {mode === "login" ? "Welcome back" : "Create your studio"}
          </h2>
          <p className="mt-1 text-[13px] text-muted">
            {mode === "login" ? "Sign in to keep building your stories." : "Your first project is a few words away."}
          </p>

          <Tabs
            className="mt-5"
            value={mode}
            onChange={setMode}
            tabs={[
              { value: "login", label: "Sign in" },
              { value: "register", label: "Create account" },
            ]}
          />

          <form onSubmit={submit} className="mt-5 space-y-4">
            {mode === "register" && (
              <Field label="Name">
                <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Your name" autoComplete="name" />
              </Field>
            )}
            <Field label="Email">
              <Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" autoComplete="email" />
            </Field>
            <Field label="Password" hint={mode === "register" ? "At least 8 characters." : undefined}>
              <Input type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" autoComplete={mode === "login" ? "current-password" : "new-password"} />
            </Field>
            <Button type="submit" className="w-full" size="lg" disabled={loading}>
              {loading ? "Please wait…" : mode === "login" ? "Sign in" : "Create account"}
              {!loading && <ArrowRight size={15} />}
            </Button>
          </form>
          <p className="mt-5 text-center text-[11px] leading-relaxed text-muted">
            The first account becomes the workspace owner. Provider API keys are encrypted and never sent to the browser.
          </p>
        </motion.div>
      </div>
    </div>
  );
}
