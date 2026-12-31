import { Bell, BookOpen, Bookmark, Briefcase, ClipboardList, FileText, FolderGit2, GraduationCap, LayoutDashboard, Megaphone, MessageCircle, MessagesSquare, Search, Shield, ScrollText,
  Sparkles, Star, Trophy, UserCheck, Users, UserSearch, Wand2, Bot, Inbox, Flag, Heart, ListChecks, ScanSearch, Settings, Route, Map, HeartPulse, Hourglass, Handshake } from 'lucide-react'

import type { LucideIcon } from 'lucide-react'
import type { Role } from './types'

export type NavItem = [id: string, label: string, icon: LucideIcon, roles: Role[], group: string]
export const NAV: NavItem[] = [
  ['dashboard', 'Dashboard', LayoutDashboard, ['job seeker', 'recruiter', 'mentor', 'administrator', 'guest'], 'WORKSPACE'],
  ['jobs', 'Find jobs', Search, ['job seeker', 'guest'], 'WORKSPACE'],
  ['applications', 'My applications', ClipboardList, ['job seeker'], 'WORKSPACE'],
  ['saved', 'Saved jobs', Bookmark, ['job seeker'], 'WORKSPACE'],
  ['postings', 'Job postings', Briefcase, ['recruiter'], 'RECRUITING'],
  ['applicants', 'Applicants', ListChecks, ['recruiter'], 'RECRUITING'],
  ['talent', 'Talent search', UserSearch, ['recruiter'], 'RECRUITING'],
  ['ranking', 'CV ranking', ScanSearch, ['recruiter'], 'RECRUITING'],
  ['requests', 'Requests', Inbox, ['mentor'], 'MENTORING'],
  ['mentees', 'My mentees', UserCheck, ['mentor'], 'MENTORING'],
  ['studio', 'Career Studio', Sparkles, ['job seeker', 'guest'], 'GROW'],
  ['resume', 'CV Builder', FileText, ['job seeker'], 'GROW'],
  ['portfolio', 'Portfolio', FolderGit2, ['job seeker'], 'GROW'],
  ['courses', 'Courses', GraduationCap, ['job seeker', 'guest'], 'GROW'],
  ['mentors', 'Mentors', Users, ['job seeker', 'guest'], 'GROW'],
  ['users', 'Users', Users, ['administrator'], 'ADMIN'],
  ['moderation', 'Moderation', Flag, ['administrator'], 'ADMIN'],
  ['ai', 'AI settings', Sparkles, ['administrator'], 'ADMIN'],
  ['announce', 'Announcements', Megaphone, ['administrator'], 'ADMIN'],
  ['audit', 'Audit log', ScrollText, ['administrator'], 'ADMIN'],
  ['travel', 'Travel planner', Map, ['job seeker', 'recruiter', 'mentor', 'administrator', 'guest'], 'CAMEROON SERVICES'],
  ['trips', 'My trips', Route, ["job seeker", "recruiter", "mentor", "administrator"], "CAMEROON SERVICES"],
  ['health', 'Health guidance', HeartPulse, ['job seeker', 'recruiter', 'mentor', 'administrator', 'guest'], 'CAMEROON SERVICES'],
  ['queues', 'Service queues', Hourglass, ['job seeker', 'recruiter', 'mentor', 'administrator', 'guest'], 'CAMEROON SERVICES'],
  ['placements', 'Placements', Handshake, ['recruiter', 'administrator'], 'CAMEROON SERVICES'],
  ['messages', 'Messages', MessageCircle, ['job seeker', 'recruiter', 'mentor', 'administrator'], 'CONNECT'],
  ['community', 'Community', MessagesSquare, ['job seeker', 'recruiter', 'mentor', 'administrator', 'guest'], 'CONNECT'],
  ['assistant', 'AI Assistant', Bot, ['job seeker', 'recruiter', 'mentor', 'administrator', 'guest'], 'CONNECT'],
]
// The 4 most useful tabs per role for the mobile bottom bar (a 5th "More" opens the full menu).
export const TABS: Record<string, string[]> = {
  'job seeker': ['dashboard', 'jobs', 'assistant', 'messages'],
  recruiter: ['dashboard', 'postings', 'applicants', 'messages'],
  mentor: ['dashboard', 'requests', 'messages', 'community'],
  administrator: ['dashboard', 'users', 'moderation', 'messages'],
  guest: ['dashboard', 'jobs', 'mentors', 'assistant'],
}
export const navFor = (role: Role) => NAV.filter((n) => n[3].includes(role))
