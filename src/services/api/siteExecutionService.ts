import { apiClient } from './apiClient';

export interface SiteDto {
  id: string;
  project_id: string;
  code: string;
  name: string;
  location: string | null;
  status: string;
}

export interface ExecutionTaskDto {
  id: string;
  project_id: string;
  code: string;
  title_en: string;
  title_ar: string | null;
  planned_quantity: string;
  completed_quantity: string;
  progress_percent: string;
  priority: string;
  status: string;
}

export interface DailyReportDto {
  id: string;
  report_number: string;
  project_id: string;
  report_date: string;
  work_performed: string;
  status: string;
}

export interface WorkerDto {
  id: string;
  code: string;
  name_en: string;
  trade: string;
  employment_type: string;
}

export interface EquipmentDto {
  id: string;
  code: string;
  name: string;
  category: string;
  ownership_type: string;
  status: string;
}

export interface InspectionDto {
  id: string;
  project_id: string;
  inspection_type: string;
  inspection_date: string;
  result: string;
  status: string;
}

export interface HSERecordDto {
  id: string;
  project_id: string;
  record_type: string;
  severity: string;
  occurred_on: string;
  description: string;
  status: string;
}

export interface MilestoneDto {
  id: string;
  project_id: string;
  title: string;
  due_date: string | null;
  status: string;
}

export interface ProjectProgressSummaryDto {
  project_id: string;
  total_tasks: number;
  completed_tasks: number;
  weighted_progress_percent: string;
  weighting_method: string;
  calculated_at: string;
}

export const siteExecutionService = {
  listSites(projectId?: string) {
    return apiClient.get<SiteDto[]>(`/sites${projectId ? `?project_id=${projectId}` : ''}`);
  },
  listTasks(projectId?: string) {
    return apiClient.get<ExecutionTaskDto[]>(`/tasks${projectId ? `?project_id=${projectId}` : ''}`);
  },
  listDailyReports(projectId?: string) {
    return apiClient.get<DailyReportDto[]>(`/daily-reports${projectId ? `?project_id=${projectId}` : ''}`);
  },
  listWorkers() {
    return apiClient.get<WorkerDto[]>('/workers');
  },
  listEquipment() {
    return apiClient.get<EquipmentDto[]>('/equipment');
  },
  listInspections(projectId?: string) {
    return apiClient.get<InspectionDto[]>(`/inspections${projectId ? `?project_id=${projectId}` : ''}`);
  },
  listHSERecords() {
    return apiClient.get<HSERecordDto[]>('/hse-records');
  },
  listMilestones(projectId?: string) {
    return apiClient.get<MilestoneDto[]>(`/milestones${projectId ? `?project_id=${projectId}` : ''}`);
  },
  getProjectProgress(projectId: string) {
    return apiClient.get<ProjectProgressSummaryDto>(`/projects/${projectId}/progress-summary`);
  },
};
