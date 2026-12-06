// FILE: src/app/(factory)/factory/tasks/[taskSlug]/page.tsx
// Task detail: the rendered instruction, the files behind tabs (diff viewer
// for the reference patch, highlighted tests, task.toml, Dockerfile), the
// validation evidence, the test lists and the archive download.
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { ArrowLeft, Download, GitCommitHorizontal } from 'lucide-react';
import Markdown from '@/components/shared/Markdown';
import FactoryPageHeader from '@/components/factory/shared/FactoryPageHeader';
import SnapshotBanner from '@/components/factory/shared/SnapshotBanner';
import CodeView from '@/components/factory/shared/CodeView';
import DiffViewer from '@/components/factory/shared/DiffViewer';
import FactoryEmptyState from '@/components/factory/shared/FactoryEmptyState';
import TaskFileTabs from '@/components/factory/tasks/TaskFileTabs';
import TaskValidationCard from '@/components/factory/tasks/TaskValidationCard';
import TestListCard from '@/components/factory/tasks/TestListCard';
import { getTaskDetail, getTaskFile } from '@/lib/factory/factory-data';
import { getFactoryTaskArchiveUrl } from '@/api/factory-api';
import { shortCommit } from '@/components/factory/shared/factory-format';
import { FileX2 } from 'lucide-react';
import type { ReactNode } from 'react';

export const dynamic = 'force-dynamic';

type Params = Promise<{ taskSlug: string }>;

export async function generateMetadata({ params }: { params: Params }) {
  const { taskSlug } = await params;
  return { title: decodeURIComponent(taskSlug) };
}

function fileOrEmpty(content: string | null, render: (text: string) => ReactNode): ReactNode {
  return content == null
    ? <FactoryEmptyState icon={<FileX2 size={18} />} title="File not available" description="This file was not found for the task." />
    : render(content);
}

export default async function FactoryTaskDetailPage({ params }: { params: Params }) {
  const taskSlug = decodeURIComponent((await params).taskSlug);
  const result = await getTaskDetail(taskSlug);
  if (!result) notFound();
  const { data: task, source } = result;
  const [patch, featureTests, taskToml, dockerfile] = await Promise.all([
    getTaskFile(taskSlug, 'solution-patch', source),
    getTaskFile(taskSlug, 'feature-tests', source),
    getTaskFile(taskSlug, 'task-toml', source),
    getTaskFile(taskSlug, 'dockerfile', source),
  ]);
  const isLive = source === 'live';

  return (
    <>
      <Link href="/factory/tasks" className="fx-button fx-button--ghost fx-button--small m-nudge m-nudge--back" style={{ marginBottom: 12, marginLeft: -8 }}>
        <ArrowLeft size={13} className="m-nudge__icon" aria-hidden /> All tasks
      </Link>
      <FactoryPageHeader
        eyebrow={<span style={{ display: 'inline-flex', gap: 6, flexWrap: 'wrap' }}>
          <span className="fx-badge" data-category={task.category}>{task.category}</span>
          <span className="fx-badge">{task.difficulty}</span>
          <span className="fx-badge">{task.generatorMode}</span>
        </span>}
        title={<span className="fx-mono" style={{ fontSize: 'clamp(18px, 3vw, 24px)', overflowWrap: 'anywhere' }}>{task.taskSlug}</span>}
        subtitle={<>
          {task.description}
          {task.repository && (
            <span className="fx-mono fx-faint" style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 6, fontSize: 'var(--fx-text-sm)' }}>
              <GitCommitHorizontal size={13} aria-hidden /> {task.repository} @ {shortCommit(task.baseCommit)}{task.releaseTag ? ` · ${task.releaseTag}` : ''}
            </span>
          )}
        </>}
        actions={isLive
          ? <a href={getFactoryTaskArchiveUrl(taskSlug)} className="fx-button" download><Download size={14} aria-hidden /> Download archive</a>
          : <button type="button" className="fx-button" disabled title="Downloads need the Factory service"><Download size={14} aria-hidden /> Download archive</button>}
      />
      <SnapshotBanner source={source} />
      <div className="fx-grid" style={{ gridTemplateColumns: 'minmax(0, 1fr)', alignItems: 'start' }}>
        <div className="fx-grid fx-detail-columns">
          <div className="fx-grid" style={{ minWidth: 0 }}>
            <section className="fx-card ui-rise" aria-labelledby="instruction-heading">
              <div className="fx-card-header"><h2 id="instruction-heading" className="fx-card-title">Instruction</h2><span className="fx-faint fx-mono" style={{ fontSize: 11 }}>instruction.md</span></div>
              <div className="fx-card-body fx-prose"><Markdown>{task.instructionMarkdown}</Markdown></div>
            </section>
            <TaskFileTabs tabs={[
              { id: 'patch', label: 'Solution patch', content: fileOrEmpty(patch, (text) => <DiffViewer patch={text} />) },
              { id: 'tests', label: 'Feature tests', content: fileOrEmpty(featureTests, (text) => <CodeView code={text} language="python" label="Feature tests" />) },
              { id: 'toml', label: 'task.toml', content: fileOrEmpty(taskToml ?? task.taskToml, (text) => <CodeView code={text} language="toml" label="task.toml" />) },
              { id: 'dockerfile', label: 'Dockerfile', content: fileOrEmpty(dockerfile, (text) => <CodeView code={text} language="dockerfile" label="Dockerfile" />) },
            ]} />
          </div>
          <aside className="fx-grid ui-stagger" style={{ minWidth: 0, alignContent: 'start' }} aria-label="Task evidence">
            <TaskValidationCard task={task} />
            <TestListCard failToPass={task.failToPass} passToPassSample={task.passToPass.sample} passToPassCount={task.passToPass.count} />
          </aside>
        </div>
      </div>
    </>
  );
}
