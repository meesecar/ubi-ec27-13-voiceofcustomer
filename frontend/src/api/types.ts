export type UserRole = 'handler' | 'approver';

export interface UserPublic {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserPublic;
}

export interface TrendBucket {
  label: string;
  count: number;
}

export interface FilterOptions {
  products: string[];
  states: string[];
  themes: string[];
}

export interface TrendsResponse {
  total_complaints: number;
  by_product: TrendBucket[];
  by_issue: TrendBucket[];
  by_state: TrendBucket[];
  by_month: TrendBucket[];
  by_theme: TrendBucket[];
  available_filters: FilterOptions;
}

export interface ComplaintThemeDetail {
  name: string;
  method: 'keyword' | 'llm' | 'manual' | string;
  confidence: number;
}

export interface ComplaintSummary {
  complaint_id: string;
  date_received: string;
  product: string;
  sub_product: string | null;
  issue: string;
  sub_issue: string | null;
  company: string | null;
  state: string | null;
  zip_code: string | null;
  submitted_via: string | null;
  company_response: string | null;
  timely_response: boolean | null;
  narrative_preview: string | null;
  themes: string[];
}

export interface ComplaintListResponse {
  items: ComplaintSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export type ResponsePlanStatus = 'draft' | 'ready_to_send' | 'rejected' | string;

export interface ResponsePlanBrief {
  id: number;
  status: ResponsePlanStatus;
  created_at: string;
  decided_at: string | null;
}

export interface ComplaintDetail {
  complaint_id: string;
  date_received: string;
  product: string;
  sub_product: string | null;
  issue: string;
  sub_issue: string | null;
  narrative: string | null;
  company: string | null;
  state: string | null;
  zip_code: string | null;
  submitted_via: string | null;
  company_response: string | null;
  timely_response: boolean | null;
  themes: ComplaintThemeDetail[];
  response_plans: ResponsePlanBrief[];
}

export interface ComplaintFilterParams {
  product?: string;
  issue?: string;
  state?: string;
  theme?: string;
  q?: string;
  date_from?: string;
  date_to?: string;
}

export interface ApiErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    request_id?: string;
  };
}
