// Shared domain types (mirror the FastAPI responses).
export type Role = 'job seeker' | 'recruiter' | 'mentor' | 'administrator' | 'guest'

export interface Preferences { language: 'English' | 'French'; theme: 'dark' | 'light'; email_notifications: boolean; push_notifications: boolean; sms_notifications: boolean }
export interface Education { id?: string; school: string; degree: string; field: string; start: string; end: string; details: string }
export interface Experience { id?: string; title: string; company: string; location?: string; start: string; end: string; current?: boolean; description: string }
export interface Profile {
  name: string; email?: string; location?: string; headline?: string; about?: string; personal_phone?: string; picture?: string
  skills?: string[]; education?: Education[]; experience?: Experience[]; languages?: { name: string; level: string }[]; certifications?: string[]
  links?: { linkedin?: string; github?: string; website?: string }; desired_role?: string; open_to_work?: boolean; visible_to_recruiters?: boolean
  company?: string; position?: string; industry?: string; company_website?: string; company_about?: string; company_size?: string
  title?: string; focus?: string[]; bio?: string; years_experience?: number; availability?: string; linkedin?: string
  [key: string]: any
}
export interface User { id: string; name: string; email: string; role: Role; verified: boolean; status: string; demo: boolean; guest: boolean; profile: Profile; preferences: Preferences; created_at: string; last_login_at: string | null }
export interface Counts { notifications: number; messages: number }
export interface AuthResult { user: User; counts: Counts }

export interface Match { score: number; matched: string[]; missing: string[]; level: string }
export interface Job {
  id: string; title: string; company: string; location: string; remote: boolean; type: string; level: string; salary_min: number; salary_max: number; min_years: number
  education: string; skills: string[]; nice_skills: string[]; summary: string; description: string; responsibilities: string[]; requirements: string[]
  status: 'open' | 'closed'; featured: boolean; posted_by: string; created_at: string; deadline: string
  saved?: boolean; application?: { id: string; status: string } | null; match?: Match; applicants?: number
}
export interface Application { id: string; user_id: string; job_id: string; job_title: string; company: string; candidate_name: string; status: string; cover_note: string; created_at: string; updated_at: string; history: { status: string; at: string }[]; [key: string]: any }

export interface ResumeData {
  name: string; email: string; phone: string; location: string; headline: string; summary: string; skills: string[]
  experience: { id?: string; title: string; company: string; location?: string; start: string; end: string; current: boolean; bullets: string[] }[]
  education: Omit<Education, 'id'>[]; projects: { title: string; description: string; url?: string; skills?: string[] }[]
  languages: { name: string; level: string }[]; certifications: string[]; links: Record<string, string>
}
export interface Resume { id?: string; title: string; template: string; job_id?: string | null; data: ResumeData }
export interface Ats { score: number; sections: Record<string, boolean>; missing_keywords: string[]; tips: string[] }

export interface Toast { id: number; text: string; tone: string }
