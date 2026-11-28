/** Типы ответов API. Соответствуют схемам в api/app/schemas/. */

export type AgeGroup = 'kids' | 'teens' | 'adults';
export type Role = 'student' | 'trainer' | 'owner';

export interface Discipline {
  id: string;
  code: string;
  name: string;
  description: string | null;
}

export interface Group {
  id: string;
  name: string;
  slug: string;
  age_group: AgeGroup;
  age_min: number | null;
  age_max: number | null;
  discipline: Discipline;
}

export interface ScheduleSlot {
  id: string;
  group_id: string;
  group_name: string;
  discipline: string;
  age_group: AgeGroup;
  /** 0 — понедельник. */
  weekday: number;
  /** «19:00:00» */
  start_time: string;
  duration_min: number;
}

export interface Plan {
  id: string;
  code: string;
  name: string;
  sessions_per_week: number | null;
  duration_days: number;
  price_kzt: number;
  description: string | null;
}

export interface Belt {
  id: string;
  code: string;
  name: string;
  order_index: number;
  color_hex: string;
  max_stripes: number;
  is_kids: boolean;
}

export interface User {
  id: string;
  role: Role;
  full_name: string;
  phone: string;
  email: string | null;
  birth_date: string | null;
  is_active: boolean;
  created_at: string;
}

export interface StudentProfile {
  join_date: string;
  about: string | null;
  emergency_contact: string | null;
  parent_user_id: string | null;
}

export interface Me {
  user: User;
  profile: StudentProfile | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

// ── Кабинет ученика: /me/* (api/app/schemas/student.py) ──────────────

export interface MyProfile {
  id: string;
  role: Role;
  full_name: string;
  phone: string;
  email: string | null;
  birth_date: string | null;
  age: number | null;
  join_date: string | null;
  about: string | null;
  emergency_contact: string | null;
}

export interface Criterion {
  code: string;
  title: string;
  /** topics_ratio — процент освоенных тем, 0–100 (так считает progress_service). */
  unit: 'hours' | 'months_in_belt' | 'topics_ratio' | 'attendance_pct' | 'competitions' | 'manual';
  required_value: number;
  /** null — критерий ручной, его подтверждает тренер. */
  current_value: number | null;
  met: boolean;
}

export interface Progress {
  discipline: { id: string; code: string; name: string };
  current_belt: Belt;
  stripes: number;
  is_default_belt: boolean;
  /** Пояс указал сам ученик, тренер ещё не подтвердил. */
  self_reported: boolean;
  belt_since: string;
  days_in_belt: number;
  months_in_belt: number;
  next_belt: Belt | null;
  criteria: Criterion[];
  readiness_pct: number | null;
  ready_for_promotion: boolean;
  training_hours_in_belt: number;
  training_hours_total: number;
  attendance_pct_in_belt: number | null;
  attendance_pct_total: number | null;
  topics_mastered: number;
  topics_total: number;
  competitions_in_belt: number;
}

export interface MyGroup {
  id: string;
  name: string;
  slug: string;
  age_group: AgeGroup;
  discipline: Discipline;
  joined_at: string;
  trainer_name: string | null;
}

export interface MySchedule {
  /** false — ученик ни в одной группе, в slots расписание всего клуба. */
  has_groups: boolean;
  slots: ScheduleSlot[];
}

export interface AttendanceItem {
  session_id: string;
  date: string;
  starts_at: string;
  ends_at: string;
  group_id: string;
  group_name: string;
  status: 'present' | 'absent';
  status_label: string;
  participation: 'training' | 'observer' | null;
  is_late: boolean;
  checked_in_at: string | null;
}

export interface AttendanceMonth {
  month: string;
  items: AttendanceItem[];
  present: number;
  absent: number;
  total: number;
  attendance_pct: number | null;
  training_hours: number;
}

// ── Панель тренера: /admin/* (api/app/schemas/admin.py) ──────────────

export interface BeltBadge {
  discipline_code: string;
  discipline_name: string;
  belt_code: string;
  belt_name: string;
  color_hex: string;
  stripes: number;
  max_stripes: number;
  is_default: boolean;
  self_reported: boolean;
}

export type MembershipState = 'active' | 'expired' | 'none';

export interface StudentListItem {
  id: string;
  full_name: string;
  phone: string;
  birth_date: string | null;
  age: number | null;
  is_active: boolean;
  belts: BeltBadge[];
  groups: { id: string; name: string; slug: string }[];
  training_hours: number;
  attendance_pct: number | null;
  membership_status: MembershipState;
  membership_ends_at: string | null;
  last_visit_at: string | null;
}

export interface StudentList {
  total: number;
  items: StudentListItem[];
}

export interface StudentCard {
  profile: MyProfile;
  is_active: boolean;
  groups: MyGroup[];
  progress: Progress[];
  training_hours: number;
  attendance_pct: number | null;
  membership_status: MembershipState;
  membership_ends_at: string | null;
}

// ── Чек-ин (api/app/schemas/checkin.py) ──────────────────────────────

export type Participation = 'training' | 'observer';

export interface SessionBrief {
  id: string;
  group_id: string;
  group_name: string;
  discipline_name: string;
  starts_at: string;
  ends_at: string;
  status: 'planned' | 'open' | 'closed' | 'cancelled';
  note: string | null;
}

export interface MyCheckin {
  participation: Participation;
  is_late: boolean;
  checked_in_at: string;
  method: 'qr' | 'manual' | 'mass' | 'kiosk';
}

export interface CurrentSession {
  session: SessionBrief | null;
  can_check_in: boolean;
  opens_at: string | null;
  attendance: MyCheckin | null;
  request: 'pending' | 'rejected' | null;
}

export interface CheckinResult {
  session: SessionBrief;
  attendance: MyCheckin;
  already: boolean;
  has_debt: boolean;
}

export interface SessionListItem extends SessionBrief {
  present: number;
  expected: number;
  pending_requests: number;
  is_now: boolean;
}

export interface RosterItem {
  student_id: string;
  full_name: string;
  in_group: boolean;
  membership_status: MembershipState;
  attendance: MyCheckin | null;
  has_debt: boolean;
}

export interface SessionDetail {
  session: SessionBrief;
  is_now: boolean;
  roster: RosterItem[];
  requests: { student_id: string; full_name: string; participation: Participation; created_at: string }[];
}
