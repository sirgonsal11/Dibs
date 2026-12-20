import { type FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router";

import { registerPath, useNext } from "../lib/next";

import { useLogin } from "../api/auth";
import { Field } from "../components/Field";

export function LoginPage() {
  const login = useLogin();
  const navigate = useNavigate();
  const next = useNext();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    login.mutate({ email: email.trim(), password }, { onSuccess: () => navigate(next, { replace: true }) });
  }

  return (
    <main className="flex flex-1 flex-col justify-center py-10">
      <h1 className="text-3xl font-bold text-teal-800">Dibs</h1>
      <p className="mb-8 mt-1 text-stone-600">Log in to your flat.</p>

      <form onSubmit={submit} className="space-y-4">
        <Field
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />
        <Field
          label="Password"
          name="password"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        {login.error && (
          <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
            {login.error.message}
          </p>
        )}
        <button
          type="submit"
          disabled={login.isPending}
          className="w-full rounded-lg bg-teal-700 px-4 py-3 text-base font-semibold text-white active:bg-teal-800 disabled:opacity-60"
        >
          {login.isPending ? "Logging in…" : "Log in"}
        </button>
      </form>

      <p className="mt-6 text-center text-sm text-stone-600">
        New here?{" "}
        <Link to={registerPath(next)} className="font-medium text-teal-700 underline">
          Create an account
        </Link>
      </p>
    </main>
  );
}
