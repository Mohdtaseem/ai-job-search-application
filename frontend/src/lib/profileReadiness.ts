type ProfileSearchData = {
  linkedin_headline?: string | null
  technical_skills?: string[] | null
  experience?: Array<{ title?: string | null }> | null
}

export function hasSearchableProfile(profile: ProfileSearchData | null | undefined): boolean {
  const hasHeadline = Boolean(profile?.linkedin_headline?.trim())
  const hasExperienceTitle = Boolean(profile?.experience?.some((item) => item.title?.trim()))
  const hasSkills = Boolean(profile?.technical_skills?.some((skill) => skill.trim()))
  return hasHeadline || hasExperienceTitle || hasSkills
}
