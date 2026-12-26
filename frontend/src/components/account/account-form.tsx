"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";

import { Field } from "@/components/account/field";
import { InlineError } from "@/components/inline-error";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/api/client";
import { useAccount, useSignIn, useSignOut, useSignUp } from "@/lib/api/queries";

const MIN_PASSWORD_LENGTH = 10;
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

type Mode = "sign-up" | "sign-in";

const COPY: Record<Mode, { title: string; submit: string; switchLabel: string }> = {
  "sign-up": {
    title: "Create an account",
    submit: "Create account",
    switchLabel: "I already have an account",
  },
  "sign-in": { title: "Sign in", submit: "Sign in", switchLabel: "I need to create an account" },
};

const KNOWN_FAILURES: Record<number, string> = {
  401: "The email or password is incorrect.",
  409: "We could not create this account. Try signing in instead.",
  429: "Too many tries. Wait a minute and try again.",
};

function validate(mode: Mode, email: string, password: string) {
  return {
    email: EMAIL_PATTERN.test(email) ? undefined : "Enter a valid email address.",
    password:
      mode === "sign-up" && password.length < MIN_PASSWORD_LENGTH
        ? `Use at least ${MIN_PASSWORD_LENGTH} characters.`
        : password
          ? undefined
          : "Enter your password.",
  };
}

function SignedIn({ email }: { email: string | null | undefined }) {
  const router = useRouter();
  const signOut = useSignOut();

  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-4xl font-normal sm:text-5xl">Your account</h1>
      <p className="text-lg">
        Signed in as <strong className="font-semibold">{email}</strong>.
      </p>
      {signOut.isError && <InlineError onRetry={() => signOut.mutate()} />}
      <div className="flex flex-col gap-3 sm:flex-row">
        <Button size="lg" asChild>
          <Link href="/history">Your saved results</Link>
        </Button>
        <Button
          size="lg"
          variant="outline"
          disabled={signOut.isPending}
          onClick={() => signOut.mutate(undefined, { onSuccess: () => router.replace("/") })}
        >
          Sign out
        </Button>
      </div>
    </div>
  );
}

export function AccountForm() {
  const router = useRouter();
  const claiming = useSearchParams().get("claim") === "1";
  const headingRef = useRef<HTMLHeadingElement>(null);
  const passwordToggleId = useId();
  const [mode, setMode] = useState<Mode>("sign-up");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const account = useAccount();
  const signUp = useSignUp();
  const signIn = useSignIn();
  const request = mode === "sign-up" ? signUp : signIn;

  useEffect(() => {
    headingRef.current?.focus();
  }, [account.isSuccess]);

  if (account.isPending) {
    return (
      <div role="status" aria-label="Loading" className="flex max-w-md flex-col gap-3">
        <Skeleton className="h-8 w-2/3" />
        <Skeleton className="h-10 w-full" />
        <Skeleton className="h-10 w-full" />
      </div>
    );
  }
  if (account.isError) {
    return <InlineError onRetry={() => account.refetch()} />;
  }
  if (account.data.authenticated) {
    return <SignedIn email={account.data.email} />;
  }

  const errors = validate(mode, email, password);
  const invalid = Boolean(errors.email || errors.password);
  const knownFailure =
    request.error instanceof ApiError ? KNOWN_FAILURES[request.error.status] : undefined;

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    setSubmitted(true);
    if (invalid) {
      return;
    }
    request.mutate(
      { email: email.trim(), password },
      { onSuccess: () => router.replace(claiming ? "/check-in/results" : "/history") },
    );
  };
  const switchMode = () => {
    signUp.reset();
    signIn.reset();
    setSubmitted(false);
    setMode(mode === "sign-up" ? "sign-in" : "sign-up");
  };

  return (
    <div className="flex w-full max-w-md flex-col gap-6">
      <h1 ref={headingRef} tabIndex={-1} className="text-4xl font-normal sm:text-5xl outline-none">
        {COPY[mode].title}
      </h1>
      {claiming && mode === "sign-up" && (
        <p className="text-lg">Your result is kept with your account until you delete it.</p>
      )}
      <form onSubmit={submit} noValidate className="flex flex-col gap-5">
        <Field
          id="email"
          label="Email"
          type="email"
          autoComplete="email"
          value={email}
          error={submitted ? errors.email : undefined}
          onChange={(event) => setEmail(event.target.value)}
        />
        <Field
          id="password"
          label="Password"
          type={showPassword ? "text" : "password"}
          autoComplete={mode === "sign-up" ? "new-password" : "current-password"}
          hint={mode === "sign-up" ? `At least ${MIN_PASSWORD_LENGTH} characters.` : undefined}
          value={password}
          error={submitted ? errors.password : undefined}
          onChange={(event) => setPassword(event.target.value)}
        >
          <div className="flex items-center gap-2">
            <Checkbox
              id={passwordToggleId}
              checked={showPassword}
              onCheckedChange={(checked) => setShowPassword(checked === true)}
            />
            <label htmlFor={passwordToggleId} className="inline-flex min-h-6 items-center text-sm">
              Show password
            </label>
          </div>
        </Field>
        {request.isError &&
          (knownFailure ? (
            <p role="alert" className="text-sm text-destructive">
              {knownFailure}
            </p>
          ) : (
            <InlineError onRetry={() => submit()} />
          ))}
        <Button size="lg" type="submit" disabled={request.isPending}>
          {request.isPending ? "Please wait..." : COPY[mode].submit}
        </Button>
      </form>
      <Button variant="link" className="self-start px-0" onClick={switchMode}>
        {COPY[mode].switchLabel}
      </Button>
    </div>
  );
}
