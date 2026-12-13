export type Role = 'admin' | 'coordinator' | 'tutor' | 'applicant';
export type RiskLevel = 'low' | 'medium' | 'high';

export interface User {
  id: number; email: string; full_name: string; role: Role; phone: string | null;
  is_active: boolean; created_at: string; last_login_at: string | null; profile?: Profile | null;
}
export interface Profile {
  document_id: string | null; birth_date: string | null; address: string | null; city: string | null;
  undergraduate_degree: string | null; university: string | null; graduation_year: number | null; current_job: string | null;
}
export interface Program {
  id: number; code: string; name: string; description: string | null; coordinator_id: number | null;
  coordinator_name: string | null; is_active: boolean; created_at: string;
}
export interface Call {
  id: number; program_id: number; program_name: string; name: string; start_date: string; end_date: string;
  min_completion_pct: number; requirements: string | null; status: 'draft' | 'open' | 'closed'; enrolled_count: number;
}
export interface Activity {
  id: number; course_id: number; title: string; description: string | null; type: 'activity' | 'project' | 'exam';
  weight: number; due_date: string; is_mandatory: boolean;
}
export interface Course {
  id: number; call_id: number; call_name: string; program_id: number; program_name: string; name: string;
  description: string | null; start_date: string; end_date: string; passing_score: number; requirements: string | null;
  is_active: boolean; total_weight: number; activities: Activity[];
}
export interface EnrollmentSummary {
  id: number; applicant_id: number; applicant_name: string; applicant_email: string; program_id: number;
  program_name: string; call_id: number; call_name: string; tutor_id: number | null; tutor_name: string | null;
  status: string; enrolled_at: string; progress_pct: number; days_remaining: number | null; pending: number;
  overdue: number; followups: number; risk_level: RiskLevel; risk_reasons: string[];
}
export interface ActivityProgress {
  id: number; course_id: number; title: string; type: string; weight: number; due_date: string; is_mandatory: boolean;
  status: 'approved' | 'submitted' | 'rejected' | 'not_submitted'; score: number | null; days_left: number;
  overdue: boolean; compliance: string; last_evidence_id: number | null;
}
export interface CourseProgress {
  id: number; name: string; passing_score: number; progress_pct: number; grade: number; passed: boolean;
  activities: ActivityProgress[];
}
export interface Progress {
  progress_pct: number; expected_pct: number; completed: number; pending: number; overdue: number; total: number;
  rejected_pending: number; days_remaining: number | null; next_due_date: string | null; last_activity_at: string;
  inactivity_days: number; unanswered_followups: number; meets_requirements: boolean; risk_level: RiskLevel;
  risk_reasons: string[]; courses: CourseProgress[];
}
export interface Evidence {
  id: number; enrollment_id: number; activity_id: number; activity_title: string; course_name: string;
  applicant_name: string; original_filename: string; content_type: string; size_bytes: number; sha256: string;
  uploaded_at: string; applicant_comment: string | null; status: 'pending' | 'approved' | 'rejected';
  score: number | null; observations: string | null; reviewer_id: number | null; reviewer_name: string | null;
  reviewed_at: string | null;
}
export interface FollowUp {
  id: number; enrollment_id: number; number: number; code: string; tutor_id: number | null; tutor_name: string | null;
  applicant_name: string; contact_at: string; contact_type: string; result: string; action_taken: string | null;
  observations: string | null; commitments: string | null; recommendations: string | null; next_action: string | null;
  next_action_date: string | null; evidence_filename: string | null; applicant_response: string | null;
  response_at: string | null; case_status: string; created_at: string;
}
export interface AuditEntry {
  id: number; timestamp: string; actor_id: number | null; actor_name: string | null; actor_role: string | null;
  action: string; entity_type: string; entity_id: number | null; applicant_id: number | null;
  enrollment_id: number | null; description: string; data: unknown; ip_address: string | null;
}
export interface EnrollmentDetail {
  summary: EnrollmentSummary;
  applicant: { id: number; full_name: string; email: string; phone: string | null; last_login_at: string | null; profile: Profile | null };
  call: { id: number; name: string; start_date: string; end_date: string; min_completion_pct: number; requirements: string | null };
  progress: Progress; evidences: Evidence[]; followups: FollowUp[]; can_manage: boolean;
}
export interface Notification {
  id: number; recipient_id: number; recipient_email: string; enrollment_id: number | null; kind: string;
  subject: string; body: string; status: string; created_at: string; is_read: boolean;
}
export interface Page<T> { items: T[]; total: number; }
export interface ChartItem { label: string; value: number; unanswered?: number; }
export interface Dashboard {
  generated_at: string;
  kpis: Record<string, number>;
  charts: Record<string, ChartItem[]>;
  at_risk: { enrollment_id: number; applicant_name: string; program_name: string; tutor_name: string | null;
             progress_pct: number; risk_level: RiskLevel; risk_reasons: string[]; days_remaining: number | null }[];
}
export interface RiskSettings {
  inactivity_days_high: number; unanswered_followups_high: number; overdue_activities_high: number;
  deadline_near_days_medium: number; progress_gap_medium: number; low_progress_pct_medium: number;
  rejected_evidences_medium: number;
}
