"use client";

import { useState } from "react";

const cases = [
  { name: "Handmade, made easy to find.", kind: "Retail & craft", ask: "A shopper asks about custom gifts, workshop visits, or shipping.", context: "Store hours · Custom orders · Delivery & returns", language: "English · Hindi · Gujarati" },
  { name: "The right clinic details, spoken clearly.", kind: "Clinics & wellness", ask: "A patient checks OPD hours, consultation fees, or how to book.", context: "Doctor schedules · Fees · Directions & booking", language: "English · Hindi · Gujarati · Marathi" },
  { name: "From a craving to a confident order.", kind: "Food & D2C", ask: "A customer checks ingredients, allergens, shelf life, and festival delivery.", context: "Ingredients · Dietary needs · Delivery cutoffs", language: "English · Hindi · Gujarati · Bengali · Tamil" },
  { name: "Make the next class easier to choose.", kind: "Education", ask: "A student compares course schedules, syllabus, fees, or eligibility.", context: "Batch times · Syllabus · Fees & scholarships", language: "English · Hindi · Marathi · Telugu · Tamil · Bengali" },
  { name: "Answers for the people building with you.", kind: "SaaS & developer tools", ask: "A developer asks about rate limits, webhooks, plans, or security.", context: "API docs · Plan limits · Security & support", language: "English · Hindi" },
  { name: "Let your work introduce itself.", kind: "Portfolios & consulting", ask: "A prospective client asks about projects, experience, or availability.", context: "Project outcomes · Skills · Availability & contact", language: "English · Hindi · Gujarati" },
];

export function UseCasesSection() {
  const [active, setActive] = useState(0);
  const selected = cases[active];
  return (
    <section id="use-cases" className="svw-use-cases" aria-labelledby="svw-use-cases-title">
      <div className="svw-container svw-use-cases-layout">
        <header className="svw-use-cases-intro">
          <h2 id="svw-use-cases-title">Useful in the moments customers need an answer.</h2>
          <p>Give your voice widget the details people actually ask for, from a product sheet to a whole website.</p>
          <a href="/docs">See how to prepare your content</a>
        </header>
        <div className="svw-case-list" role="tablist" aria-label="Voice widget use cases" aria-orientation="vertical">
          {cases.map((item, i) => (
            <button key={item.kind} id={`case-tab-${i}`} role="tab" aria-selected={active === i} aria-controls="case-detail" tabIndex={active === i ? 0 : -1}
              onClick={() => setActive(i)}
              onKeyDown={(event) => {
                const columns = matchMedia("(max-width: 620px)").matches ? 2 : 1;
                const offsets: Record<string, number> = {
                  ArrowDown: columns, ArrowUp: -columns, ArrowRight: 1, ArrowLeft: -1,
                };
                const offset = offsets[event.key];
                if (!offset) return;
                event.preventDefault();
                const next = (i + offset + cases.length) % cases.length;
                setActive(next);
                document.getElementById(`case-tab-${next}`)?.focus();
              }}>
              <span>{item.kind}</span><strong>{item.name}</strong><span aria-hidden>{active === i ? "−" : "+"}</span>
            </button>
          ))}
        </div>
        <article id="case-detail" className="svw-case-detail" role="tabpanel" aria-labelledby={`case-tab-${active}`} tabIndex={0} key={active}>
          <span className="svw-case-kicker">{selected.kind}</span>
          <h3>{selected.name}</h3>
          <p>{selected.ask}</p>
          <dl><div><dt>Good context to add</dt><dd>{selected.context}</dd></div><div><dt>Suggested languages</dt><dd>{selected.language}</dd></div></dl>
          <a href="/builder">Build your widget</a>
        </article>
      </div>
    </section>
  );
}
