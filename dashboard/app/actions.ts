"use server";
// Server actions: run on the Next.js server, called from forms.
import { revalidatePath } from "next/cache";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { decide, TOKEN_COOKIE } from "@/lib/api";

export async function signIn(form: FormData) {
  const token = String(form.get("token") ?? "").trim();
  (await cookies()).set(TOKEN_COOKIE, token, {
    httpOnly: true, sameSite: "strict", secure: process.env.NODE_ENV === "production", path: "/",
  });
  redirect("/");
}

export async function signOut() {
  (await cookies()).delete(TOKEN_COOKIE);
  redirect("/login");
}

export async function decideAnswer(form: FormData) {
  await decide(String(form.get("question_id")), form.get("approve") === "true");
  revalidatePath("/");
}
