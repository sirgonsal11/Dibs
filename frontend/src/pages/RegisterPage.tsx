import { type FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router";

import { loginPath, useNext } from "../lib/next";

import { useRegister } from "../api/auth";
import { Field } from "../components/Field";

export function RegisterPage() {
  const register = useRegister();
  const navigate = useNavigate();
  const next = useNext();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    register.mutate(
      { display_name: name.trim(), email: email.trim(), password },
      { onSuccess: () => navigate(next, { replace: true }) },
    );
  }

  return (
    <main className="flex flex-1 flex-col justify-center py-10">
      <h1 className="text-3xl font-bold text-teal-800">Create your account</h1>
      <p className="mb-8 mt-1 text-stone-600">Your flatmates will see your name.</p>

      <form onSubmit={submit} className="space-y-4">
        <Field
          label="Your name"
          name="name"
          autoComplete="name"
          required
          maxLength={100}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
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
          autoComplete="new-password"
          required
          minLength={8}
          maxLength={128}
          hint="At least 8 characters."
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        {register.error && (
          <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
            {register.error.message}
          </p>
        )}
        <button
          type="submit"
          disabled={register.isPending}
          className="w-full rounded-lg bg-teal-700 px-4 py-3 text-base font-semibold text-white active:bg-teal-800 disabled:opacity-60"
        >
          {register.isPending ? "Creating…" : "Create account"}
        </button>
      </form>

      <p className="mt-6 text-center text-sm text-stone-600">
        Already have an account?{" "}
        <Link to={loginPath(next)} className="font-medium text-teal-700 underline">
          Log in
        </Link>
      </p>
    </main>
  );
}
