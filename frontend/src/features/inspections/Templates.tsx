import { useQuery } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { useMe } from "@/app/session";
import { Modal } from "@/components/Dialog";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorState, Field, InlineError, Input, PageHeader, Skeleton } from "@/components/ui";
import { api, isApiError } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useWrite } from "@/lib/mutations";
import type { Template, TemplateItem } from "@/lib/types";

type ItemDraft = { question: string; category: string; required: boolean };

function ItemsEditor({ items, onChange }: { items: ItemDraft[]; onChange: (items: ItemDraft[]) => void }) {
  const update = (i: number, patch: Partial<ItemDraft>) => onChange(items.map((it, j) => (j === i ? { ...it, ...patch } : it)));
  const move = (i: number, d: number) => {
    const next = [...items];
    const [x] = next.splice(i, 1);
    next.splice(i + d, 0, x!);
    onChange(next);
  };
  return (
    <ol className="space-y-2">
      {items.map((it, i) => (
        <li key={i} className="rounded-md border border-line p-3">
          <div className="flex items-start gap-2">
            <span className="mt-2 w-5 shrink-0 font-mono text-xs text-muted">{i + 1}.</span>
            <div className="grid flex-1 gap-2 sm:grid-cols-[1fr_160px]">
              <label className="sr-only" htmlFor={`q-${i}`}>
                Question {i + 1}
              </label>
              <Input id={`q-${i}`} value={it.question} placeholder="Question" onChange={(e) => update(i, { question: e.target.value })} />
              <label className="sr-only" htmlFor={`c-${i}`}>
                Category for question {i + 1}
              </label>
              <Input id={`c-${i}`} value={it.category} placeholder="Category" onChange={(e) => update(i, { category: e.target.value })} />
              <label className="flex items-center gap-2 text-[13px] text-ink">
                <input type="checkbox" className="size-4 accent-navy-900" checked={it.required} onChange={(e) => update(i, { required: e.target.checked })} /> Required
              </label>
            </div>
            <div className="flex shrink-0 flex-col gap-1 sm:flex-row">
              <Button size="sm" variant="ghost" disabled={i === 0} onClick={() => move(i, -1)} aria-label={`Move question ${i + 1} up`}>
                <ArrowUp className="size-3.5" aria-hidden />
              </Button>
              <Button size="sm" variant="ghost" disabled={i === items.length - 1} onClick={() => move(i, 1)} aria-label={`Move question ${i + 1} down`}>
                <ArrowDown className="size-3.5" aria-hidden />
              </Button>
              <Button size="sm" variant="ghost" disabled={items.length === 1} onClick={() => onChange(items.filter((_, j) => j !== i))} aria-label={`Remove question ${i + 1}`}>
                <Trash2 className="size-3.5" aria-hidden />
              </Button>
            </div>
          </div>
        </li>
      ))}
      <li>
        <Button size="sm" onClick={() => onChange([...items, { question: "", category: items.at(-1)?.category ?? "", required: true }])}>
          <Plus className="size-3.5" aria-hidden /> Add question
        </Button>
      </li>
    </ol>
  );
}

function errorsText(err: unknown): string | null {
  if (!err) return null;
  if (isApiError(err)) {
    const fields = Object.entries(err.fieldErrors);
    if (fields.length) return fields.map(([k, v]) => `${k.replace("items.", "Question ").replace(/\.(\w+)$/, " $1")}: ${v}`).join(" · ");
    return err.message;
  }
  return "That didn't work.";
}

function VersionEditor({ template, onDone }: { template?: Template; onDone: () => void }) {
  const current = template?.versions.find((v) => v.version === template.published_version);
  const [title, setTitle] = useState("");
  const [note, setNote] = useState("");
  const [items, setItems] = useState<ItemDraft[]>(current ? current.items.map((i: TemplateItem) => ({ question: i.question, category: i.category, required: i.required })) : [{ question: "", category: "", required: true }]);
  const write = useWrite<Record<string, unknown>>({
    path: template ? `/inspection-templates/${template.id}/versions` : "/inspection-templates",
    success: template ? `Version ${template.published_version + 1} published` : "Template created",
    onSuccess: onDone,
  });
  return (
    <div className="space-y-4">
      {template ? (
        <Field id="note" label="What changed" required>
          <Input id="note" value={note} onChange={(e) => setNote(e.target.value)} />
        </Field>
      ) : (
        <Field id="tt" label="Template name" required>
          <Input id="tt" value={title} onChange={(e) => setTitle(e.target.value)} />
        </Field>
      )}
      <ItemsEditor items={items} onChange={setItems} />
      <InlineError message={errorsText(write.error)} />
      <div className="flex justify-end gap-2">
        <Button onClick={onDone}>Cancel</Button>
        <Button variant="primary" loading={write.isPending} onClick={() => write.mutate(template ? { change_note: note, items } : { title, items })}>
          {template ? "Publish new version" : "Create template"}
        </Button>
      </div>
      <p className="text-xs text-muted">Published versions are immutable. Inspections already scheduled keep the version they started with.</p>
    </div>
  );
}

export default function Templates() {
  const me = useMe();
  const q = useQuery({ queryKey: ["templates"], queryFn: () => api<Template[]>("/inspection-templates") });
  const [selected, setSelected] = useState<{ t: string; v: number } | null>(null);
  const [editing, setEditing] = useState<Template | "new" | null>(null);

  return (
    <>
      <PageHeader
        title="Inspection templates"
        meta="Versioned checklists. Editing publishes a new version."
        actions={
          me.permissions.manage_templates ? (
            <Button variant="primary" onClick={() => setEditing("new")}>
              <Plus className="size-4" aria-hidden /> New template
            </Button>
          ) : null
        }
      />
      {q.isPending ? <Skeleton rows={4} /> : null}
      {q.isError ? <ErrorState error={q.error} onRetry={() => void q.refetch()} /> : null}
      {q.data && q.data.length === 0 ? <EmptyState title="No templates yet" /> : null}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        {q.data?.map((t) => {
          const shownVersion = selected?.t === t.id ? selected.v : t.published_version;
          const version = t.versions.find((v) => v.version === shownVersion);
          return (
            <Card key={t.id} aria-labelledby={`t-${t.id}`}>
              <CardHeader
                id={`t-${t.id}`}
                title={t.title}
                actions={
                  me.permissions.manage_templates ? (
                    <Button size="sm" onClick={() => setEditing(t)}>
                      Edit as new version
                    </Button>
                  ) : null
                }
              />
              <div className="flex flex-wrap items-center gap-1.5 border-b border-line px-4 py-2" role="group" aria-label={`${t.title} versions`}>
                {t.versions.map((v) => (
                  <button
                    key={v.id}
                    type="button"
                    aria-pressed={v.version === shownVersion}
                    onClick={() => setSelected({ t: t.id, v: v.version })}
                    className={v.version === shownVersion ? "rounded-sm bg-navy-900 px-2 py-0.5 font-mono text-xs text-white" : "rounded-sm px-2 py-0.5 font-mono text-xs text-muted hover:bg-hover"}
                  >
                    v{v.version}
                  </button>
                ))}
                {version ? (
                  <span className="ml-auto text-xs text-muted">
                    {version.version === t.published_version ? <Badge tone="ok">Current</Badge> : null} {formatDate(version.created_at)} · used by {version.inspections_using}
                  </span>
                ) : null}
              </div>
              {version?.change_note ? <p className="border-b border-line px-4 py-2 text-xs text-muted">Change: {version.change_note}</p> : null}
              <ol className="divide-y divide-line">
                {version?.items.map((i) => (
                  <li key={i.id} className="flex items-start gap-3 px-4 py-2">
                    <span className="w-5 shrink-0 font-mono text-xs text-muted">{i.position}.</span>
                    <span className="flex-1 text-[13px] text-ink">{i.question}</span>
                    <span className="shrink-0 text-xs text-muted">{i.category}</span>
                    {!i.required ? <span className="shrink-0 text-xs text-subtle">optional</span> : null}
                  </li>
                ))}
              </ol>
            </Card>
          );
        })}
      </div>
      <Modal open={editing !== null} onOpenChange={(o) => !o && setEditing(null)} title={editing === "new" ? "New template" : `New version of ${editing?.title ?? ""}`} wide>
        {editing ? <VersionEditor template={editing === "new" ? undefined : editing} onDone={() => setEditing(null)} /> : null}
      </Modal>
      <Card className="mt-4 p-4 text-[13px] text-muted">
        Fail and N/A answers always need a note. Required items must be answered before an inspection can be submitted.
      </Card>
    </>
  );
}
