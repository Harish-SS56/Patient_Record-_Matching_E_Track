import {
  ArrowRight, BarChart3, BrainCircuit, ClipboardCheck, DatabaseZap, FileSearch, GitMerge, Layers, LockKeyhole, Network, ScanSearch, ShieldCheck, Sparkles, UserRoundCheck, Users,
} from "lucide-react";
import { useEffect, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Logo } from "../../app/layout-parts";
import { ButtonLink } from "../../ui";
import { EVIDENCE, allPairs } from "./evidence";
import { MatchCardVisual } from "./MatchCardVisual";

const NAV = [
  ["How it works", "#how"],
  ["Features", "#features"],
  ["Evidence", "#evidence"],
  ["Safety", "#safety"],
] as const;

const pct = (v: number, d = 2) => `${(v * 100).toFixed(d)}%`;
const int = (v: number) => v.toLocaleString("en-US");

function Section({ id, title, kicker, intro, children, tone = "light" }: { id: string; title: string; kicker: string; intro?: ReactNode; children: ReactNode; tone?: "light" | "tint" }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className={tone === "tint" ? "bg-white" : undefined}>
      <div className="mx-auto max-w-6xl px-5 py-16 sm:px-8 sm:py-24">
        <p className="text-sm font-semibold uppercase tracking-wider text-brand-700">{kicker}</p>
        <h2 id={`${id}-title`} className="mt-2 max-w-3xl text-3xl font-semibold tracking-tight text-ink-950 sm:text-4xl">{title}</h2>
        {intro && <p className="mt-4 max-w-3xl text-lg text-ink-700">{intro}</p>}
        <div className="mt-10">{children}</div>
      </div>
    </section>
  );
}

const STEPS = [
  { icon: Layers, title: "Standardise", text: "Names, dates, phones and addresses from every source are cleaned into one shape: accents folded, nicknames and initials kept, impossible values dropped rather than guessed." },
  { icon: ScanSearch, title: "Find candidates", text: `Comparing every record with every other is hopeless. Eleven cheap searches (sound-alike names, shared phone, birth date, member number…) propose a short list; together they keep ${pct(EVIDENCE.blockingRecall)} of the true pairs.` },
  { icon: BrainCircuit, title: "Score each pair", text: "A gradient-boosted model compares 40 signals and returns a calibrated probability. Constraints stop it from rewarding a mismatch, and each score comes with its reasons." },
  { icon: GitMerge, title: "Decide and group", text: "Confident pairs link, doubtful ones go to a person, clear misses stay apart. A consistency check keeps look-alikes (twins, Jr and Sr) from chaining into one wrong patient." },
];

const FEATURES = [
  { icon: FileSearch, title: "Look up anyone, however messy", text: "Type what you know, even misspelt or half empty, and see the ranked people it could be, with a plain-language reason for each score." },
  { icon: ClipboardCheck, title: "A review desk built for speed", text: "The most uncertain pairs first, side by side, differences highlighted. Keyboard shortcuts to decide in a second; every decision is recorded." },
  { icon: Sparkles, title: "AI second opinions that only advise", text: "A language model reads the pair and argues both sides. It never changes a link: only a person's click does. If one provider is down, the next in the chain answers." },
  { icon: Network, title: "See how records relate", text: "An entity graph shows each record as a dot and each pair score as a line, so the one weak link holding a group together stands out." },
  { icon: BarChart3, title: "Measured, with error bars", text: "Precision, recall and F1 with confidence intervals, calibration, threshold curves and an error analysis, all from data the model never trained on." },
  { icon: LockKeyhole, title: "Accounts and roles", text: "Sign in as a viewer, reviewer or administrator. Viewers can look; reviewers and administrators can change links. Sessions end on their own." },
];

function Bar({ label, value, tone, note }: { label: string; value: number; tone: "muted" | "brand"; note: string }) {
  return (
    <li className="grid items-center gap-x-4 gap-y-1 sm:grid-cols-[13rem_1fr_4.5rem]">
      <span className="text-sm font-medium text-ink-800">{label}</span>
      <span className="h-3.5 overflow-hidden rounded-r-md bg-ink-100" role="img" aria-label={`${label}: ${pct(value, 1)}. ${note}`}>
        <span className={`block h-full rounded-r-md ${tone === "brand" ? "bg-brand-600" : "bg-ink-400"}`} style={{ width: `${value * 100}%` }} />
      </span>
      <span className="text-right text-base font-semibold tabular-nums text-ink-950">{value.toFixed(4)}</span>
    </li>
  );
}

export default function LandingPage() {
  useEffect(() => {
    const previous = document.title;
    document.title = "Linkage · Find the same patient across every system";
    return () => {
      document.title = previous;
    };
  }, []);
  const naive = allPairs(EVIDENCE.records);

  return (
    <div className="bg-canvas">
      <a href="#main" className="skip-link">Skip to the content</a>

      <div className="on-dark relative isolate overflow-hidden bg-ink-950 text-white">
        <div className="bg-grid absolute inset-0 -z-10 [mask-image:radial-gradient(ellipse_at_top,black,transparent_75%)]" aria-hidden />
        <div className="absolute -right-40 -top-40 -z-10 size-[34rem] rounded-full bg-brand-600/30 blur-3xl" aria-hidden />
        <header>
          <nav className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-5 sm:px-8" aria-label="Main">
            <Logo tone="dark" />
            <ul className="hidden items-center gap-7 text-sm md:flex">
              {NAV.map(([label, href]) => (
                <li key={href}><a href={href} className="text-ink-200 transition-colors hover:text-white">{label}</a></li>
              ))}
            </ul>
            <div className="flex items-center gap-2">
              <ButtonLink to="/login" variant="ghost" size="sm" className="text-white hover:bg-white/10 hover:text-white">Sign in</ButtonLink>
              <ButtonLink to="/app" variant="onDark" size="sm">Open the app</ButtonLink>
            </div>
          </nav>
        </header>

        <main id="main">
          <div className="mx-auto grid max-w-6xl items-center gap-12 px-5 pb-20 pt-10 sm:px-8 lg:grid-cols-[1.05fr_1fr] lg:pb-28 lg:pt-16">
            <div className="animate-fade-up">
              <p className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3.5 py-1 text-sm text-brand-100 ring-1 ring-white/15">
                <UserRoundCheck className="size-4" aria-hidden /> Patient record matching, with a person in charge
              </p>
              <h1 className="mt-6 text-4xl font-semibold leading-[1.08] tracking-tight sm:text-5xl lg:text-[3.4rem]">
                One patient, many records. <span className="text-brand-300">One reliable answer.</span>
              </h1>
              <p className="mt-6 max-w-xl text-lg leading-relaxed text-ink-200">
                Hospitals, clinics, pharmacies and insurers each write the same person differently. Linkage finds the records that belong together,
                explains every decision and sends only the doubtful ones to a reviewer.
              </p>
              <div className="mt-9 flex flex-wrap gap-3">
                <ButtonLink to="/app" size="lg" variant="onDark" icon={<ArrowRight className="size-5" aria-hidden />} className="flex-row-reverse">Try a match</ButtonLink>
                <ButtonLink to="/login" size="lg" variant="outlineOnDark">Sign in</ButtonLink>
              </div>
              <dl className="mt-12 grid max-w-xl grid-cols-3 gap-6 border-t border-white/15 pt-6">
                <div>
                  <dt className="text-sm text-ink-300">Pairwise F1</dt>
                  <dd className="text-2xl font-semibold tabular-nums">{EVIDENCE.f1.model.toFixed(4)}</dd>
                </div>
                <div>
                  <dt className="text-sm text-ink-300">True pairs found</dt>
                  <dd className="text-2xl font-semibold tabular-nums">{pct(EVIDENCE.recall, 1)}</dd>
                </div>
                <div>
                  <dt className="text-sm text-ink-300">Links that are right</dt>
                  <dd className="text-2xl font-semibold tabular-nums">{pct(EVIDENCE.precision, 1)}</dd>
                </div>
              </dl>
              <p className="mt-3 text-xs text-ink-300">Measured on {int(EVIDENCE.records)} held-out synthetic records.</p>
            </div>
            <MatchCardVisual />
          </div>
        </main>
      </div>

      <Section
        id="problem"
        kicker="The problem"
        title="The same person, written five different ways"
        intro="A patient is registered at the hospital, seen at a clinic, fills a prescription and files a claim. Nothing joins those records, so a missed link means a history that is incomplete and a wrong link means someone else's."
      >
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            ["Typos and nicknames", "Mikey Walkr · Michael Walker · M. Walker"],
            ["Formats that differ", "28/01/1981 · 1981-01-28 · (555) 010-2299 · 5550102299"],
            ["Missing fields", "A claim with no street. A prescription with no phone. A date of birth left as 1900-01-01."],
            ["Look-alike people", "Twins, a father and son called John Smith Sr and Jr, siblings at one address."],
          ].map(([t, d]) => (
            <li key={t} className="rounded-card border border-line bg-white p-5 shadow-card">
              <h3 className="font-semibold text-ink-950">{t}</h3>
              <p className="mt-2 text-sm leading-relaxed text-ink-700">{d}</p>
            </li>
          ))}
        </ul>
      </Section>

      <Section id="how" tone="tint" kicker="How it works" title="Four steps from raw records to one patient" intro="Each step is a separate, tested module, and each can be inspected on its own.">
        <ol className="grid gap-5 md:grid-cols-2">
          {STEPS.map(({ icon: Icon, title, text }, i) => (
            <li key={title} className="relative rounded-card border border-line bg-canvas p-6">
              <span className="absolute right-5 top-4 text-5xl font-semibold text-ink-200" aria-hidden>{i + 1}</span>
              <span className="grid size-11 place-items-center rounded-xl bg-brand-700 text-white"><Icon className="size-5" aria-hidden /></span>
              <h3 className="mt-4 text-lg font-semibold text-ink-950"><span className="sr-only">Step {i + 1}: </span>{title}</h3>
              <p className="mt-2 leading-relaxed text-ink-700">{text}</p>
            </li>
          ))}
        </ol>
      </Section>

      <Section id="features" kicker="What is in the box" title="Everything a review team needs" intro="From the first look-up to the audit trail, in one place.">
        <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map(({ icon: Icon, title, text }) => (
            <li key={title} className="rounded-card border border-line bg-white p-6 shadow-card transition-shadow hover:shadow-pop">
              <span className="grid size-10 place-items-center rounded-lg bg-brand-100 text-brand-800"><Icon className="size-5" aria-hidden /></span>
              <h3 className="mt-4 font-semibold text-ink-950">{title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-ink-700">{text}</p>
            </li>
          ))}
        </ul>
      </Section>

      <Section
        id="evidence"
        tone="tint"
        kicker="Evidence"
        title="Measured on data the model never saw"
        intro={`Pairwise F1 on the held-out development partition: ${int(EVIDENCE.records)} records from several source systems. The model is compared with the two baselines a team would try first.`}
      >
        <div className="grid items-start gap-10 lg:grid-cols-[1.4fr_1fr]">
          <div>
            <ul className="space-y-5">
              <Bar label="Exact match on name and birth date" value={EVIDENCE.f1.exact} tone="muted" note="the simplest baseline" />
              <Bar label="Hand-tuned rules" value={EVIDENCE.f1.rules} tone="muted" note="a weighted-rules baseline" />
              <Bar label="Linkage (model + consistent clustering)" value={EVIDENCE.f1.model} tone="brand" note="the shipped system" />
            </ul>
            <p className="mt-6 text-sm text-ink-700">
              The shipped system's 95% interval is {EVIDENCE.modelInterval[0].toFixed(4)} to {EVIDENCE.modelInterval[1].toFixed(4)}. Numbers are for synthetic data and come
              from the project's evaluation report; the final score on the sealed test partition may differ slightly, and the project documents by how much and why.
            </p>
          </div>
          <dl className="grid grid-cols-2 gap-4">
            <div className="rounded-card border border-line bg-canvas p-5">
              <dt className="text-sm text-ink-700">Candidate pairs to score</dt>
              <dd className="mt-1 text-3xl font-semibold tabular-nums text-ink-950">{int(EVIDENCE.candidatePairs)}</dd>
              <dd className="mt-1 text-xs text-ink-600">instead of {int(naive)}</dd>
            </div>
            <div className="rounded-card border border-line bg-canvas p-5">
              <dt className="text-sm text-ink-700">True pairs that reach the model</dt>
              <dd className="mt-1 text-3xl font-semibold tabular-nums text-ink-950">{pct(EVIDENCE.blockingRecall)}</dd>
              <dd className="mt-1 text-xs text-ink-600">blocking recall</dd>
            </div>
            <div className="col-span-2 rounded-card border border-line bg-canvas p-5">
              <dt className="text-sm text-ink-700">Where it is weakest</dt>
              <dd className="mt-1 text-sm leading-relaxed text-ink-800">Records with a missing birth date and a common name. The error analysis lists every miss and why.</dd>
            </div>
          </dl>
        </div>
      </Section>

      <Section id="safety" kicker="Safety and privacy" title="Built so a person stays in charge">
        <ul className="grid gap-5 md:grid-cols-3">
          {[
            { icon: Users, title: "Humans decide", text: "The model proposes. The AI assistant advises. Only a reviewer's click merges or splits patients, and it is recorded with who, when and why." },
            { icon: ShieldCheck, title: "Synthetic data only", text: "Everything here is generated, not real patient data, and only synthetic records are ever shown to a language-model provider." },
            { icon: DatabaseZap, title: "Scores never depend on AI", text: "The language model is kept off the scoring path, so the match results are reproducible and the same without any API key." },
          ].map(({ icon: Icon, title, text }) => (
            <li key={title} className="rounded-card border border-line bg-white p-6 shadow-card">
              <Icon className="size-6 text-brand-700" aria-hidden />
              <h3 className="mt-3 font-semibold text-ink-950">{title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-ink-700">{text}</p>
            </li>
          ))}
        </ul>
        <p className="mt-6 max-w-3xl text-sm text-ink-600">
          This is a hackathon prototype. It is not a certified medical device and makes no compliance claims. A real deployment would need its own security and
          privacy review.
        </p>
      </Section>

      <div className="on-dark bg-ink-950 text-white">
        <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-6 px-5 py-14 sm:px-8 md:flex-row md:items-center">
          <div>
            <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">See it on a record of your own</h2>
            <p className="mt-2 max-w-xl text-ink-200">Type a name and a birth date, misspelt if you like, and watch it find the person.</p>
          </div>
          <div className="flex flex-wrap gap-3">
            <ButtonLink to="/app" size="lg" variant="onDark">Open the app</ButtonLink>
            <ButtonLink to="/login" size="lg" variant="outlineOnDark">Sign in</ButtonLink>
          </div>
        </div>
      </div>

      <footer className="border-t border-line bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-8 text-sm text-ink-600 sm:px-8">
          <Logo />
          <p>Value Health AI/ML Hackathon 2027 · Track E, patient record matching</p>
          <nav aria-label="Footer" className="flex gap-5">
            <Link className="hover:text-ink-950" to="/login">Sign in</Link>
            <Link className="hover:text-ink-950" to="/app">Open the app</Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
