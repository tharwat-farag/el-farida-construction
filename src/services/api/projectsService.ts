import { apiClient } from './apiClient';
import { API_ENDPOINTS } from './apiConfig';

export type ProjectActivityDto = 'contracting' | 'development';
export type ProjectStatusDto =
  | 'planned'
  | 'in_progress'
  | 'on_hold'
  | 'completed'
  | 'cancelled'
  | 'archived';
export type ProjectOperationalStatusDto = Exclude<ProjectStatusDto, 'archived'>;
export type ProjectPriorityDto = 'low' | 'medium' | 'high' | 'critical';
export type ProjectRoleDto =
  | 'project_manager'
  | 'engineer'
  | 'accountant'
  | 'supervisor'
  | 'viewer';
export type ProjectSortByDto =
  | 'created_at'
  | 'name'
  | 'start_date'
  | 'expected_completion_date'
  | 'progress_percent';
export type ProjectSortOrderDto = 'asc' | 'desc';

export interface ContractingDetailsDto {
  construction_type?: string | null;
  building_type?: string | null;
  floors_count?: number | null;
  buildings_count?: number | null;
  built_up_area_sqm?: string | number | null;
  land_area_sqm?: string | number | null;
  construction_scope?: string | null;
  contract_type?: string | null;
  contract_reference?: string | null;
  contract_date?: string | null;
  contract_value?: string | number | null;
}

export interface DevelopmentDetailsDto {
  development_type?: string | null;
  land_area_sqm?: string | number | null;
  total_development_area_sqm?: string | number | null;
  buildings_count?: number | null;
  total_units_count?: number | null;
  residential_units_count?: number | null;
  commercial_units_count?: number | null;
  administrative_units_count?: number | null;
  development_model?: string | null;
  ownership_model?: string | null;
  planned_launch_date?: string | null;
}

export interface ProjectDto {
  id: string;
  company_id: string;
  code: string;
  name: string;
  description?: string | null;
  activity: ProjectActivityDto;
  category?: string | null;
  status: ProjectStatusDto;
  priority: ProjectPriorityDto;
  progress_percent: string | number;
  customer_id?: string | null;
  customer_name?: string | null;
  customer_code?: string | null;
  project_manager_id?: string | null;
  project_manager_name?: string | null;
  location?: string | null;
  address?: string | null;
  city?: string | null;
  country?: string | null;
  start_date?: string | null;
  expected_completion_date?: string | null;
  actual_completion_date?: string | null;
  currency_code: string;
  budget_amount: string | number;
  total_area_sqm?: string | number | null;
  notes?: string | null;
  contracting_details?: ContractingDetailsDto | null;
  development_details?: DevelopmentDetailsDto | null;
  created_by?: string | null;
  updated_by?: string | null;
  created_at: string;
  updated_at: string;
  deleted_at?: string | null;
}

export interface ProjectStatsCountsDto {
  total: number;
  planned: number;
  in_progress: number;
  on_hold: number;
  completed: number;
  cancelled: number;
  archived: number;
}

export interface ProjectListDto {
  items: ProjectDto[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  has_next_page: boolean;
  counts: ProjectStatsCountsDto;
}

export interface ProjectSummaryDto {
  project_id: string;
  budget_amount: string | number;
  actual_expenses: string | number;
  remaining_budget: string | number;
  currency_code: string;
  progress_percent: string | number;
  members_count: number;
  documents_count: number;
  tasks_count: number;
}

export interface ProjectActivityItemDto {
  id: string;
  action: string;
  actor_user_id?: string | null;
  before_data?: Record<string, unknown> | null;
  after_data?: Record<string, unknown> | null;
  created_at: string;
}

export interface ProjectMemberDto {
  id: string;
  project_id: string;
  user_id: string;
  full_name: string;
  email: string;
  project_role: ProjectRoleDto;
  is_active: boolean;
  assigned_at: string;
  removed_at?: string | null;
}

export interface ProjectQueryParams {
  page?: number;
  page_size?: number;
  search?: string;
  activity?: ProjectActivityDto;
  status?: ProjectStatusDto;
  customer_id?: string;
  include_archived?: boolean;
  sort_by?: ProjectSortByDto;
  sort_order?: ProjectSortOrderDto;
}

export interface CreateProjectPayload {
  code?: string;
  name: string;
  description?: string;
  activity: ProjectActivityDto;
  category?: string;
  customer_id?: string | null;
  project_manager_id?: string | null;
  location?: string;
  address?: string;
  city?: string;
  country?: string;
  start_date?: string;
  expected_completion_date?: string;
  priority?: ProjectPriorityDto;
  status?: ProjectOperationalStatusDto;
  progress_percent?: number;
  currency_code?: string;
  budget_amount?: number;
  total_area_sqm?: number | null;
  notes?: string;
  contracting_details?: ContractingDetailsDto;
  development_details?: DevelopmentDetailsDto;
}

export interface UpdateProjectPayload {
  name?: string;
  description?: string;
  category?: string;
  customer_id?: string | null;
  project_manager_id?: string | null;
  location?: string;
  address?: string;
  city?: string;
  country?: string;
  start_date?: string;
  expected_completion_date?: string;
  priority?: ProjectPriorityDto;
  progress_percent?: number;
  currency_code?: string;
  budget_amount?: number;
  total_area_sqm?: number | null;
  notes?: string;
  contracting_details?: ContractingDetailsDto;
  development_details?: DevelopmentDetailsDto;
}

const buildQuery = (params: ProjectQueryParams = {}): string => {
  const parts: string[] = [];
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') {
      parts.push(
        `${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`,
      );
    }
  }
  return parts.length > 0 ? `?${parts.join('&')}` : '';
};

export const projectsService = {
  list(
    params: ProjectQueryParams = {},
    signal?: AbortSignal,
  ): Promise<ProjectListDto> {
    return apiClient.get<ProjectListDto>(
      `${API_ENDPOINTS.projects.list}${buildQuery(params)}`,
      { signal },
    );
  },

  getById(id: string): Promise<ProjectDto> {
    return apiClient.get<ProjectDto>(API_ENDPOINTS.projects.detail(id));
  },

  create(payload: CreateProjectPayload): Promise<ProjectDto> {
    return apiClient.post<ProjectDto>(API_ENDPOINTS.projects.list, payload);
  },

  update(id: string, payload: UpdateProjectPayload): Promise<ProjectDto> {
    return apiClient.patch<ProjectDto>(
      API_ENDPOINTS.projects.detail(id),
      payload,
    );
  },

  changeStatus(
    id: string,
    status: ProjectOperationalStatusDto,
    reason?: string,
    progressPercent?: number,
  ): Promise<ProjectDto> {
    return apiClient.post<ProjectDto>(
      `${API_ENDPOINTS.projects.detail(id)}/status`,
      {
        status,
        reason,
        progress_percent: progressPercent,
      },
    );
  },

  archive(id: string): Promise<ProjectDto> {
    return apiClient.post<ProjectDto>(
      `${API_ENDPOINTS.projects.detail(id)}/archive`,
    );
  },

  restore(id: string): Promise<ProjectDto> {
    return apiClient.post<ProjectDto>(
      `${API_ENDPOINTS.projects.detail(id)}/restore`,
    );
  },

  getSummary(id: string): Promise<ProjectSummaryDto> {
    return apiClient.get<ProjectSummaryDto>(
      `${API_ENDPOINTS.projects.detail(id)}/summary`,
    );
  },

  getActivity(id: string): Promise<ProjectActivityItemDto[]> {
    return apiClient.get<ProjectActivityItemDto[]>(
      `${API_ENDPOINTS.projects.detail(id)}/activity`,
    );
  },

  listMembers(id: string): Promise<ProjectMemberDto[]> {
    return apiClient.get<ProjectMemberDto[]>(
      `${API_ENDPOINTS.projects.detail(id)}/members`,
    );
  },

  addMember(
    id: string,
    userId: string,
    projectRole: ProjectRoleDto,
  ): Promise<ProjectMemberDto> {
    return apiClient.post<ProjectMemberDto>(
      `${API_ENDPOINTS.projects.detail(id)}/members`,
      { user_id: userId, project_role: projectRole },
    );
  },

  updateMemberRole(
    id: string,
    memberId: string,
    projectRole: ProjectRoleDto,
  ): Promise<ProjectMemberDto> {
    return apiClient.patch<ProjectMemberDto>(
      `${API_ENDPOINTS.projects.detail(id)}/members/${memberId}`,
      { project_role: projectRole },
    );
  },

  removeMember(id: string, memberId: string): Promise<void> {
    return apiClient.delete<void>(
      `${API_ENDPOINTS.projects.detail(id)}/members/${memberId}`,
    );
  },
};
