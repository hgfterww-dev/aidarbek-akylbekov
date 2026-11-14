export type Role = "REQUESTER" | "DISPATCHER" | "ADMIN" | "TECHNICIAN";
export type Priority = "LOW" | "NORMAL" | "HIGH";
export type RequestStatus =
  | "SUBMITTED"
  | "TRIAGED"
  | "SCHEDULED"
  | "ACCEPTED"
  | "IN_PROGRESS"
  | "BLOCKED"
  | "COMPLETED"
  | "REOPENED"
  | "CLOSED"
  | "CANCELED";
export type SlaState = "ON_TRACK" | "AT_RISK" | "OVERDUE";
export type EstimateStatus = "DRAFT" | "AWAITING_APPROVAL" | "APPROVED" | "REJECTED" | "SUPERSEDED";
export type AssetStatus = "ACTIVE" | "OUT_OF_SERVICE" | "RETIRED";

export const STATUSES: RequestStatus[] = [
  "SUBMITTED",
  "TRIAGED",
  "SCHEDULED",
  "ACCEPTED",
  "IN_PROGRESS",
  "BLOCKED",
  "COMPLETED",
  "REOPENED",
  "CLOSED",
  "CANCELED",
];
export const PRIORITIES: Priority[] = ["LOW", "NORMAL", "HIGH"];

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface Membership {
  organization_id: string;
  organization_name: string;
  timezone: string;
  role: Role;
}

export interface Me {
  user: { id: string; email: string; full_name: string };
  memberships: Membership[];
  current_organization_id: string | null;
  current_role: Role | null;
  session_expires_at: string;
}

export interface LoginResult extends Me {
  token: string | null;
  csrf_token: string | null;
}

export interface Ref {
  id: string;
  name: string;
}

export interface Sla {
  budget_minutes: number;
  due_at: string | null;
  remaining_minutes: number;
  state: SlaState;
  paused: boolean;
}

export interface RequestItem {
  id: string;
  number: number;
  title: string;
  status: RequestStatus;
  priority: Priority;
  category: Ref;
  property: Ref;
  address: string;
  technician: Ref | null;
  created_at: string;
  sla: Sla;
}

export interface AssignmentInfo {
  id: string;
  technician_id: string;
  technician_name: string;
  start_at: string;
  end_at: string;
  status: string;
}

export interface RequestDetail extends RequestItem {
  description: string;
  asset: Ref | null;
  requester: Ref;
  preferred_start_at: string | null;
  preferred_end_at: string | null;
  duplicate_of_id: string | null;
  maintenance_plan_id: string | null;
  occurrence_date: string | null;
  assignment: AssignmentInfo | null;
  estimate_status: EstimateStatus | null;
  estimate_total: number | null;
  currency: string;
  completed_at: string | null;
  closed_at: string | null;
  updated_at: string;
  allowed_actions: string[];
}

export interface Category {
  id: string;
  name: string;
  description: string;
  required_skills: string[];
  default_duration_minutes: number;
  is_enabled: boolean;
}

export interface Property {
  id: string;
  name: string;
  address: string;
  contact_instructions: string | null;
  is_active: boolean;
}

export interface Asset {
  id: string;
  property_id: string;
  category_id: string | null;
  code: string;
  name: string;
  asset_type: string | null;
  serial_number: string | null;
  installed_on: string | null;
  status: AssetStatus;
  notes: string;
}

export interface InventoryItem {
  id: string;
  code: string;
  name: string;
  unit: string;
  quantity: number;
  reorder_threshold: number;
  unit_price: number;
  is_active: boolean;
  low_stock: boolean;
}

export interface Candidate {
  technician_id: string;
  name: string;
  skills: string[];
  missing_skills: string[];
  eligible: boolean;
  reasons: string[];
  conflicting_request_ids: string[];
  active_assignments: number;
  booked_minutes_that_day: number;
}

export interface EstimateLine {
  id: string;
  inventory_item_id: string | null;
  description: string;
  quantity: number;
  unit_price: number;
  line_total: number;
}

export interface Estimate {
  id: string;
  request_id: string;
  version: number;
  previous_id: string | null;
  status: EstimateStatus;
  labor_minutes: number;
  labor_rate: number;
  labor_total: number;
  materials_total: number;
  total: number;
  currency: string;
  lines: EstimateLine[];
  created_at: string;
  submitted_at: string | null;
  decided_at: string | null;
  decided_by: string | null;
  decided_by_name: string | null;
  rejection_reason: string | null;
}

export interface FileInfo {
  id: string;
  request_id: string;
  note_id: string | null;
  kind: "INTAKE" | "COMPLETION" | "NOTE";
  original_name: string;
  content_type: string;
  size_bytes: number;
  width: number;
  height: number;
  created_at: string;
  url: string;
}

export interface Note {
  id: string;
  request_id: string;
  author_id: string;
  author_name: string;
  visibility: "PUBLIC" | "INTERNAL";
  body: string;
  created_at: string;
  attachments: FileInfo[];
}

export interface Usage {
  id: string;
  item_code: string;
  item_name: string;
  unit: string;
  quantity: number;
  unit_price_snapshot: number;
  total: number;
  created_at: string;
}

export interface Activity {
  id: string;
  at: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  actor_id: string | null;
  actor_name: string | null;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
}

export interface Notification {
  id: string;
  kind: string;
  title: string;
  body: string;
  request_id: string | null;
  read_at: string | null;
  created_at: string;
}

export interface NotificationPage extends Page<Notification> {
  unread_count: number;
}

export interface ScheduleItem {
  assignment_id: string;
  request_id: string;
  request_number: number;
  title: string;
  request_status: RequestStatus;
  technician_id: string;
  technician_name: string;
  start_at: string;
  end_at: string;
  status: string;
  conflict: boolean;
}

export interface Feedback {
  id: string;
  rating: number;
  comment: string;
  created_at: string;
}

export interface Plan {
  id: string;
  asset_id: string;
  category_id: string;
  title: string;
  description: string;
  priority: Priority;
  first_date: string;
  recurrence: "WEEKLY" | "MONTHLY";
  is_enabled: boolean;
  next_occurrence: string | null;
  generated: { request_id: string; number: number; occurrence_date: string; status: RequestStatus }[];
}

export interface Dashboard {
  range: { start: string; end: string; timezone: string };
  by_status: Record<RequestStatus, number>;
  open_requests: number;
  overdue_requests: number;
  upcoming_appointments_7d: number;
  created_in_range: number;
  completed_in_range: number;
  utilization: {
    definition: string;
    planned_minutes: number;
    available_minutes: number;
    raw_ratio: number | null;
    utilization_percent: number | null;
    technicians: {
      technician_id: string;
      name: string;
      planned_minutes: number;
      available_minutes: number;
      utilization_percent: number;
    }[];
  };
  approved_estimates_total: number;
  approved_estimates_note: string;
  material_cost_total: number;
  currency: string;
}

export interface DailySeries {
  range: { start: string; end: string; timezone: string };
  unit: string;
  points: { date: string; created: number; completed: number }[];
}

export interface Distribution {
  range: { start: string; end: string; timezone: string };
  by: "priority" | "category";
  unit: string;
  slices: { key: string; label: string; count: number }[];
}

export interface Staff {
  user_id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
}

export interface ServiceEntry {
  request_id: string;
  number: number;
  title: string;
  status: RequestStatus;
  serviced_at: string;
  technician_name: string | null;
  outcome: string;
  materials: { item_code: string; item_name: string; unit: string; quantity: number; total: number }[];
  materials_total: number;
  attachments: FileInfo[];
}

export interface AssetHistory {
  asset: Asset;
  property: { id: string; name: string; address: string };
  open_requests: RequestItem[];
  requests: RequestItem[];
  last_completed: ServiceEntry | null;
  next_maintenance: { plan_id: string; title: string; occurrence_date: string } | null;
  history: ServiceEntry[];
  currency: string;
}
