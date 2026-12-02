import { privacySummaryQuery } from "@/lib/api/privacy";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

/** How this service handles personal data, as its config sets it; readable before signing in */
export default function DataHandlingPage() {
  const { data: summary } = useQuery(privacySummaryQuery);
  if (!summary) {
    return null;
  }

  const policyUrl =
    summary.notice_url || `${import.meta.env.BASE_URL}privacy.html`;

  return (
    <main className="mx-auto max-w-2xl p-6 grid gap-6 text-sm leading-6">
      <h1 className="text-2xl font-semibold">How this service handles your data</h1>

      <section className="grid gap-2" data-testid="data-controller">
        <h2 className="text-base font-medium">Who answers for it</h2>
        <p>
          {summary.controller || "The operator of this service"} is responsible for
          the personal data it holds.{" "}
          {summary.contact_email ? (
            <>
              Write to{" "}
              <a href={`mailto:${summary.contact_email}`} className="underline">
                {summary.contact_email}
              </a>{" "}
              about it.
            </>
          ) : (
            "Ask them about it."
          )}{" "}
          Their{" "}
          <a href={policyUrl} className="underline">
            privacy policy
          </a>{" "}
          has the rest.
        </p>
      </section>

      <section className="grid gap-2">
        <h2 className="text-base font-medium">What it holds</h2>
        <ul className="list-disc pl-5">
          <li>Your email, and the accounts you sign in with.</li>
          <li>Your projects, app tokens, requests and notices.</li>
          <li>Your jobs, with their circuits and results.</li>
          <li>The day you last signed in or used an app token.</li>
          <li>
            The address each request comes from, in the server&apos;s logs.
          </li>
        </ul>
        <p>
          Your browser keeps one sign-in cookie, which the service cannot work
          without, and your choice of light or dark theme.
        </p>
      </section>

      <section className="grid gap-2" data-testid="data-retention">
        <h2 className="text-base font-medium">How long</h2>
        <ul className="list-disc pl-5">
          <li>
            {summary.inactive_user_days
              ? `Your account is erased after ${summary.inactive_user_days} days without signing in or using an app token; you are warned ${summary.inactive_warning_days} days before.`
              : "Your account is kept until you delete it."}
          </li>
          <li>Notices are kept {summary.notice_days} days.</li>
          <li>
            {summary.decided_request_days
              ? `Requests are kept ${summary.decided_request_days} days after they are decided.`
              : "Requests are kept until your account is deleted."}
          </li>
          {summary.deleted_project_days && (
            <li>
              A deleted project&apos;s record is kept {summary.deleted_project_days}{" "}
              days.
            </li>
          )}
        </ul>
      </section>

      <section className="grid gap-2" data-testid="data-export">
        <h2 className="text-base font-medium">Statistics</h2>
        <p>
          {summary.is_exported
            ? `What your jobs did — where, when, how long and how many shots, never their circuits or results — is sent to a data warehouse, naming you and your project only by random codes. Deleting your account deletes those codes, so nothing sent can be linked to you again. It waits here up to ${summary.export_keep_days} days to be sent.`
            : "Nothing is sent to a data warehouse."}
        </p>
      </section>

      <section className="grid gap-2">
        <h2 className="text-base font-medium">Your say</h2>
        <p>
          In{" "}
          <Link to="/settings" className="underline">
            Settings
          </Link>{" "}
          you can download everything held about you, leave yourself out of the
          statistics, and delete your account.
        </p>
      </section>
    </main>
  );
}
