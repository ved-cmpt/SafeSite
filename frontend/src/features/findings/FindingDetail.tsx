import { useQuery } from "@tanstack/react-query";
import { ExternalLink, Pencil, RefreshCw } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { useMe } from "@/app/session";
import { ExportLinks } from "@/components/ExportLinks";
import { Button, Card, CardHeader, Field, Input, KeyValue, LinkButton, Prose, Textarea } from "@/components/ui";
import { SourceBadge, StaleBadge } from "@/features/findings/FindingList";
import { evidenceLink, shareText } from "@/features/findings/links";
import { Notice, RecordHeader, RecordState } from "@/features/shared/RecordLayout";
import { api } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { useWrite } from "@/lib/mutations";
import type { FindingDetail as Detail } from "@/lib/types";

type Editable = Pick<Detail, "title" | "interpretation" | "uncertainty" | "proposed_follow_up" | "reviewer_role" | "verification_method">;
const FIELDS: [keyof Editable, string, "input" | "area"][] = [
  ["title", "Title", "input"],
  ["interpretation", "Interpretation", "area"],
  ["uncertainty", "Uncertainty and limits", "area"],
  ["proposed_follow_up", "Proposed follow-up", "area"],
  ["reviewer_role", "Reviewer role", "input"],
  ["verification_method", "How the follow-up will be verified", "area"],
];

function EditForm({ f, onDone }: { f: Detail; onDone: () => void }) {
  const [draft, setDraft] = useState<Editable>({
    title: f.title,
    interpretation: f.interpretation,
    uncertainty: f.uncertainty,
    proposed_follow_up: f.proposed_follow_up,
    reviewer_role: f.reviewer_role,
    verification_method: f.verification_method,
  });
  const save = useWrite<Partial<Editable> & { expected_revision: number }, Detail>({ method: "PATCH", path: `/findings/${f.id}`, success: "Finding updated", onSuccess: onDone });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const changed = Object.fromEntries(Object.entries(draft).filter(([k, v]) => v !== f[k as keyof Editable]));
    save.mutate({ expected_revision: f.revision, ...changed });
  };
  const errors = save.error && "fieldErrors" in save.error ? (save.error.fieldErrors as Record<string, string>) : {};
  return (
    <form onSubmit={submit} className="space-y-3 px-4 pb-4">
      {FIELDS.map(([key, text, kind]) => (
        <Field key={key} id={`f-${key}`} label={text} error={errors[key]}>
          {kind === "input" ? (
            <Input id={`f-${key}`} value={draft[key]} maxLength={key === "title" ? 160 : 60} onChange={(e) => setDraft({ ...draft, [key]: e.target.value })} />
          ) : (
            <Textarea id={`f-${key}`} rows={3} value={draft[key]} maxLength={4000} onChange={(e) => setDraft({ ...draft, [key]: e.target.value })} />
          )}
        </Field>
      ))}
      <div className="flex gap-2">
        <Button type="submit" variant="primary" loading={save.isPending}>
          Save changes
        </Button>
        <Button type="button" variant="ghost" onClick={onDone}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

export default function FindingDetail() {
  const { id = "" } = useParams();
  const me = useMe();
  const navigate = useNavigate();
  const q = useQuery({ queryKey: ["findings", id], queryFn: () => api<Detail>(`/findings/${id}`) });
  const [editing, setEditing] = useState(false);
  const refresh = useWrite<{ expected_revision: number }, Detail>({
    path: `/findings/${id}/refresh`,
    success: (f) => `Saved version ${f.version} from the current source`,
    onSuccess: (f) => navigate(`/app/findings/${f.id}`),
  });

  return (
    <RecordState query={q}>
      {() => {
        const f = q.data!;
        const canWrite = me.permissions.save_findings && f.is_latest;
        const snapshot = f.snapshot;
        return (
          <>
            <RecordHeader
              back={{ to: "/app/findings", label: "Findings" }}
              reference={`${f.reference} · v${f.version}`}
              title={f.title}
              badges={
                <>
                  <SourceBadge f={f} />
                  <StaleBadge f={f} />
                </>
              }
              meta={`Proposed review · saved by ${f.created_by.name}, ${formatDateTime(f.created_at)}`}
              busy={q.isFetching}
              actions={
                <>
                  {me.permissions.export ? <ExportLinks query={`finding_id=${f.id}`} label={`Download ${f.reference}`} /> : null}
                  <LinkButton to={evidenceLink({ ...f, snapshot })} variant="secondary">
                    <ExternalLink className="size-4" aria-hidden /> Reopen evidence
                  </LinkButton>
                  {canWrite && !editing ? (
                    <Button variant="secondary" onClick={() => setEditing(true)}>
                      <Pencil className="size-4" aria-hidden /> Edit
                    </Button>
                  ) : null}
                  {canWrite ? (
                    <Button variant={f.source_changed ? "primary" : "secondary"} loading={refresh.isPending} onClick={() => refresh.mutate({ expected_revision: f.revision })}>
                      <RefreshCw className="size-4" aria-hidden /> Refresh as new version
                    </Button>
                  ) : null}
                </>
              }
            />
            {!f.is_latest ? (
              <Notice tone="info">
                This version was superseded. Its numbers are kept as saved.{" "}
                {f.versions[0] ? (
                  <Link to={`/app/findings/${f.versions[0].id}`} className="font-medium underline">
                    Open version {f.versions[0].version}
                  </Link>
                ) : null}
              </Notice>
            ) : f.source_changed ? (
              <Notice>
                The source has changed since this finding was saved ({f.source_version} → {f.current_source_version ?? "unavailable"}). The numbers below are as saved; refresh to save a new version from the current data.
              </Notice>
            ) : null}
            <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
              <div className="min-w-0 space-y-4">
                <Card aria-labelledby="fd-measure">
                  <CardHeader id="fd-measure" title="Evidence" />
                  <div className="px-4 pb-4">
                    <p className="font-mono text-2xl font-semibold text-ink" data-testid="finding-share">
                      {shareText(f)}
                    </p>
                    <p className="mt-1 text-[13px] text-muted">
                      {f.measure} · {f.period_label}
                    </p>
                  </div>
                </Card>
                <Card aria-labelledby="fd-review">
                  <CardHeader id="fd-review" title="Proposed review" />
                  {editing ? (
                    <EditForm f={f} onDone={() => setEditing(false)} />
                  ) : (
                    <div className="space-y-3 px-4 pb-4 text-[13px]">
                      {FIELDS.slice(1).map(([key, text]) => (
                        <div key={key}>
                          <p className="font-medium text-ink">{text}</p>
                          {f[key] ? <Prose>{f[key]}</Prose> : <p className="text-muted">Not recorded</p>}
                        </div>
                      ))}
                      <p className="rounded-md bg-canvas px-3 py-2 text-xs text-muted">
                        A finding is a proposal for a qualified person to review. It does not create hazards, actions or records.
                      </p>
                    </div>
                  )}
                </Card>
              </div>
              <div className="min-w-0 space-y-4">
                <Card aria-labelledby="fd-source">
                  <CardHeader id="fd-source" title="Source" />
                  <div className="px-4 pb-4">
                    <KeyValue
                      items={[
                        ["Source", f.source_label],
                        ["Saved version", <span key="sv" className="font-mono text-xs break-all">{f.source_version}</span>],
                        ["Current version", <span key="cv" className="font-mono text-xs break-all">{f.current_source_version ?? "Unavailable"}</span>],
                        ["Filters", <span key="fl" className="font-mono text-xs break-all">{JSON.stringify(f.filters)}</span>],
                      ]}
                    />
                  </div>
                </Card>
                <Card aria-labelledby="fd-versions">
                  <CardHeader id="fd-versions" title="Versions" />
                  <ol className="px-4 pb-4 text-[13px]">
                    {f.versions.map((v) => (
                      <li key={v.id} className="flex items-center justify-between gap-2 border-b border-line py-1.5 last:border-0">
                        {v.id === f.id ? (
                          <span className="font-medium text-ink">v{v.version} (this)</span>
                        ) : (
                          <Link to={`/app/findings/${v.id}`} className="text-link hover:underline">
                            v{v.version}
                          </Link>
                        )}
                        <span className="font-mono text-xs text-muted">{shareText(v)}</span>
                      </li>
                    ))}
                  </ol>
                </Card>
              </div>
            </div>
          </>
        );
      }}
    </RecordState>
  );
}
