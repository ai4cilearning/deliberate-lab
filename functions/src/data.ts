/**
 * Data download utilities for Firebase Admin SDK
 */

import {Firestore, Query} from 'firebase-admin/firestore';
import {
  AgentMediatorPersonaConfig,
  AgentMediatorTemplate,
  AgentParticipantPersonaConfig,
  AgentParticipantTemplate,
  AlertMessage,
  ChatMessage,
  CohortConfig,
  CohortDownload,
  createCohortDownload,
  createExperimentDownload,
  createParticipantDownload,
  DEFAULT_LOGS_PAGE_SIZE,
  Experiment,
  ExperimentDownload,
  LogEntry,
  MediatorPromptConfig,
  ParticipantDownload,
  ParticipantProfileExtended,
  ParticipantPromptConfig,
  StageConfig,
  StageKind,
  StageParticipantAnswer,
  StagePublicData,
  UnifiedTimestamp,
} from '@deliberation-lab/utils';
import {convertTimestamps} from './data.utils';

async function getExperimentConfig(
  firestore: Firestore,
  experimentId: string,
): Promise<Experiment | undefined> {
  return (
    await firestore.collection('experiments').doc(experimentId).get()
  ).data() as Experiment | undefined;
}

async function getStageConfigs(
  firestore: Firestore,
  experimentId: string,
): Promise<StageConfig[]> {
  return (
    await firestore
      .collection('experiments')
      .doc(experimentId)
      .collection('stages')
      .get()
  ).docs.map((doc) => doc.data() as StageConfig);
}

async function getAgentMediatorTemplates(
  firestore: Firestore,
  experimentId: string,
): Promise<AgentMediatorTemplate[]> {
  const personas = (
    await firestore
      .collection('experiments')
      .doc(experimentId)
      .collection('agentMediators')
      .get()
  ).docs.map((doc) => doc.data() as AgentMediatorPersonaConfig);
  const templates: AgentMediatorTemplate[] = [];
  for (const persona of personas) {
    const prompts = (
      await firestore
        .collection('experiments')
        .doc(experimentId)
        .collection('agentMediators')
        .doc(persona.id)
        .collection('prompts')
        .get()
    ).docs.map((doc) => doc.data() as MediatorPromptConfig);
    const template: AgentMediatorTemplate = {persona, promptMap: {}};
    for (const prompt of prompts) {
      template.promptMap[prompt.id] = prompt;
    }
    templates.push(template);
  }
  return templates;
}

async function getAgentParticipantTemplates(
  firestore: Firestore,
  experimentId: string,
): Promise<AgentParticipantTemplate[]> {
  const personas = (
    await firestore
      .collection('experiments')
      .doc(experimentId)
      .collection('agentParticipants')
      .get()
  ).docs.map((doc) => doc.data() as AgentParticipantPersonaConfig);
  const templates: AgentParticipantTemplate[] = [];
  for (const persona of personas) {
    const prompts = (
      await firestore
        .collection('experiments')
        .doc(experimentId)
        .collection('agentParticipants')
        .doc(persona.id)
        .collection('prompts')
        .get()
    ).docs.map((doc) => doc.data() as ParticipantPromptConfig);
    const template: AgentParticipantTemplate = {persona, promptMap: {}};
    for (const prompt of prompts) {
      template.promptMap[prompt.id] = prompt;
    }
    templates.push(template);
  }
  return templates;
}

async function getParticipantProfiles(
  firestore: Firestore,
  experimentId: string,
): Promise<ParticipantProfileExtended[]> {
  return (
    await firestore
      .collection('experiments')
      .doc(experimentId)
      .collection('participants')
      .get()
  ).docs.map((doc) => doc.data() as ParticipantProfileExtended);
}

async function getParticipantDownload(
  firestore: Firestore,
  experimentId: string,
  profile: ParticipantProfileExtended,
): Promise<ParticipantDownload> {
  const download = createParticipantDownload(profile);
  const answers = (
    await firestore
      .collection('experiments')
      .doc(experimentId)
      .collection('participants')
      .doc(profile.privateId)
      .collection('stageData')
      .get()
  ).docs.map((doc) => doc.data() as StageParticipantAnswer);
  for (const answer of answers) {
    download.answerMap[answer.id] = answer;
  }
  return download;
}

async function getCohorts(
  firestore: Firestore,
  experimentId: string,
): Promise<CohortConfig[]> {
  return (
    await firestore
      .collection('experiments')
      .doc(experimentId)
      .collection('cohorts')
      .get()
  ).docs.map((doc) => doc.data() as CohortConfig);
}

async function getCohortChatMessages(
  firestore: Firestore,
  experimentId: string,
  cohortId: string,
  stageId: string,
): Promise<ChatMessage[]> {
  return (
    await firestore
      .collection('experiments')
      .doc(experimentId)
      .collection('cohorts')
      .doc(cohortId)
      .collection('publicStageData')
      .doc(stageId)
      .collection('chats')
      .orderBy('timestamp', 'asc')
      .get()
  ).docs.map((doc) => doc.data() as ChatMessage);
}

async function getCohortDownload(
  firestore: Firestore,
  experimentId: string,
  cohort: CohortConfig,
): Promise<CohortDownload> {
  const download = createCohortDownload(cohort);
  const publicStageData = (
    await firestore
      .collection('experiments')
      .doc(experimentId)
      .collection('cohorts')
      .doc(cohort.id)
      .collection('publicStageData')
      .get()
  ).docs.map((doc) => doc.data() as StagePublicData);
  for (const data of publicStageData) {
    download.dataMap[data.id] = data;
    if (data.kind === StageKind.CHAT) {
      download.chatMap[data.id] = await getCohortChatMessages(
        firestore,
        experimentId,
        cohort.id,
        data.id,
      );
    }
  }
  return download;
}

async function getAlertsByParticipant(
  firestore: Firestore,
  experimentId: string,
): Promise<Record<string, AlertMessage[]>> {
  const alerts = (
    await firestore
      .collection('experiments')
      .doc(experimentId)
      .collection('alerts')
      .orderBy('timestamp', 'asc')
      .get()
  ).docs.map((doc) => doc.data() as AlertMessage);

  const byParticipant: Record<string, AlertMessage[]> = {};
  for (const alert of alerts) {
    (byParticipant[alert.participantId] ??= []).push(alert);
  }
  return byParticipant;
}

export async function getStageMap(
  firestore: Firestore,
  experimentId: string,
): Promise<Record<string, StageConfig>> {
  const stageMap: Record<string, StageConfig> = {};
  for (const stage of await getStageConfigs(firestore, experimentId)) {
    stageMap[stage.id] = stage;
  }
  return stageMap;
}

export async function getParticipantMap(
  firestore: Firestore,
  experimentId: string,
): Promise<Record<string, ParticipantDownload>> {
  const participantMap: Record<string, ParticipantDownload> = {};
  for (const profile of await getParticipantProfiles(firestore, experimentId)) {
    participantMap[profile.publicId] = await getParticipantDownload(
      firestore,
      experimentId,
      profile,
    );
  }
  return participantMap;
}

export async function getCohortMap(
  firestore: Firestore,
  experimentId: string,
): Promise<Record<string, CohortDownload>> {
  const cohortMap: Record<string, CohortDownload> = {};
  for (const cohort of await getCohorts(firestore, experimentId)) {
    cohortMap[cohort.id] = await getCohortDownload(
      firestore,
      experimentId,
      cohort,
    );
  }
  return cohortMap;
}

/**
 * Options for getExperimentDownload
 */
export interface GetExperimentDownloadOptions {
  /** Whether to include participant, cohort, and alert data. Defaults to true. */
  includeParticipantData?: boolean;
}

/**
 * Build a complete ExperimentDownload structure using Firebase Admin SDK.
 *
 * @param firestore - Firestore instance from firebase-admin/firestore
 * @param experimentId - ID of the experiment to download
 * @param options - Options for what data to include
 * @returns Complete experiment download data, or null if experiment not found
 */
export async function getExperimentDownload(
  firestore: Firestore,
  experimentId: string,
  options: GetExperimentDownloadOptions = {},
): Promise<ExperimentDownload | null> {
  const {includeParticipantData = true} = options;

  const experimentConfig = await getExperimentConfig(firestore, experimentId);
  if (!experimentConfig) {
    return null;
  }

  const experimentDownload = createExperimentDownload(experimentConfig);

  experimentDownload.stageMap = await getStageMap(firestore, experimentId);

  for (const template of await getAgentMediatorTemplates(
    firestore,
    experimentId,
  )) {
    experimentDownload.agentMediatorMap[template.persona.id] = template;
  }

  for (const template of await getAgentParticipantTemplates(
    firestore,
    experimentId,
  )) {
    experimentDownload.agentParticipantMap[template.persona.id] = template;
  }

  if (includeParticipantData) {
    experimentDownload.participantMap = await getParticipantMap(
      firestore,
      experimentId,
    );
    experimentDownload.cohortMap = await getCohortMap(firestore, experimentId);

    experimentDownload.alerts = await getAlertsByParticipant(
      firestore,
      experimentId,
    );
  }

  // Convert all Timestamp objects to UnifiedTimestamp format
  return convertTimestamps(experimentDownload) as ExperimentDownload;
}

/**
 * Options for getExperimentLogs pagination.
 */
export interface GetExperimentLogsOptions {
  /** Cursor for pagination: the createdTimestamp of the last entry in the
   *  previous page. Omit to start from the beginning. */
  cursor?: UnifiedTimestamp;
  /** Max entries to return per page. Defaults to DEFAULT_LOGS_PAGE_SIZE. */
  limit?: number;
}

/**
 * Fetch log entries for an experiment using Firebase Admin SDK.
 * Supports cursor-based pagination to avoid exceeding the ~32 MB
 * Cloud Functions onCall response size limit.
 *
 * @param firestore - Firestore instance from firebase-admin/firestore
 * @param experimentId - ID of the experiment
 * @param options - Pagination options (cursor and limit)
 * @returns Array of log entries ordered by createdTimestamp, or null if experiment not found
 */
export async function getExperimentLogs(
  firestore: Firestore,
  experimentId: string,
  options: GetExperimentLogsOptions = {},
): Promise<LogEntry[] | null> {
  const pageSize = options.limit ?? DEFAULT_LOGS_PAGE_SIZE;

  // Verify experiment exists
  const experimentDoc = await firestore
    .collection('experiments')
    .doc(experimentId)
    .get();

  if (!experimentDoc.exists) {
    return null;
  }

  // Build paginated query
  let logsQuery: Query = firestore
    .collection('experiments')
    .doc(experimentId)
    .collection('logs')
    .orderBy('createdTimestamp', 'asc')
    .limit(pageSize);

  if (options.cursor) {
    const cursorMs =
      options.cursor.seconds * 1000 +
      Math.floor(options.cursor.nanoseconds / 1e6);
    logsQuery = logsQuery.startAfter(new Date(cursorMs));
  }

  // Fetch paginated logs
  const logs = (await logsQuery.get()).docs.map(
    (doc) => doc.data() as LogEntry,
  );

  // Convert all Timestamp objects to UnifiedTimestamp format
  return convertTimestamps(logs) as LogEntry[];
}
