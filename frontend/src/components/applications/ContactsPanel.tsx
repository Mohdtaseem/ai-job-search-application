import { useState, useEffect, useCallback } from 'react'
import { User, Mail, Phone, Linkedin, MoreVertical, Trash2, Edit2, Star, UserCheck, Plus, Loader2, MessageSquare, Calendar } from 'lucide-react'
import { Button } from '../ui/Button'
import { Input } from '../ui/Input'
import { Textarea } from '../ui/Textarea'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../ui/Card'
import { Label } from '../ui/Label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../ui/Select'
import { Badge } from '../ui/Badge'
import { DropdownMenu, DropdownMenuTrigger, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator } from '../ui/DropdownMenu'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from '../ui/Dialog'
import { toast } from 'react-hot-toast'
import { enhancedApplicationsApi } from '../../lib/api'
import type { Contact, ContactCreate, ContactUpdate, ContactType } from '../../types'

interface ContactsPanelProps {
  applicationId: string
}

const CONTACT_TYPES: { value: ContactType; label: string; icon: React.ElementType }[] = [
  { value: 'hiring_manager', label: 'Hiring Manager', icon: UserCheck },
  { value: 'recruiter', label: 'Recruiter', icon: User },
  { value: 'referral', label: 'Referral', icon: Star },
  { value: 'interviewer', label: 'Interviewer', icon: MessageSquare },
  { value: 'hr', label: 'HR', icon: User },
  { value: 'other', label: 'Other', icon: MoreVertical },
]

export function ContactsPanel({ applicationId }: ContactsPanelProps) {
  const [contacts, setContacts] = useState<Contact[]>([])
  const [loading, setLoading] = useState(true)
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingContact, setEditingContact] = useState<Contact | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [formData, setFormData] = useState<ContactCreate>({
    name: '',
    email: '',
    phone: '',
    linkedin_url: '',
    title: '',
    department: '',
    contact_type: 'other',
    is_primary: false,
    notes: '',
    how_met: '',
    contact_frequency_days: undefined,
  })

  const loadContacts = useCallback(async () => {
    try {
      const response = await enhancedApplicationsApi.listContacts(applicationId)
      setContacts(response.data)
    } catch (error) {
      console.error('Failed to load contacts:', error)
      toast.error('Failed to load contacts')
    } finally {
      setLoading(false)
    }
  }, [applicationId])

  useEffect(() => {
    loadContacts()
  }, [loadContacts])

  const resetForm = () => {
    setFormData({
      name: '',
      email: '',
      phone: '',
      linkedin_url: '',
      title: '',
      department: '',
      contact_type: 'other',
      is_primary: false,
      notes: '',
      how_met: '',
      contact_frequency_days: undefined,
    })
    setEditingContact(null)
  }

  const openCreateDialog = () => {
    resetForm()
    setDialogOpen(true)
  }

  const openEditDialog = (contact: Contact) => {
    setFormData({
      name: contact.name,
      email: contact.email || '',
      phone: contact.phone || '',
      linkedin_url: contact.linkedin_url || '',
      title: contact.title || '',
      department: contact.department || '',
      contact_type: contact.contact_type,
      is_primary: contact.is_primary,
      notes: contact.notes || '',
      how_met: contact.how_met || '',
      contact_frequency_days: contact.contact_frequency_days,
    })
    setEditingContact(contact)
    setDialogOpen(true)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      if (editingContact) {
        const updateData: ContactUpdate = { ...formData }
        const response = await enhancedApplicationsApi.updateContact(applicationId, editingContact.id, updateData)
        setContacts(prev => prev.map(c => c.id === editingContact.id ? response.data : c))
        toast.success('Contact updated')
      } else {
        const response = await enhancedApplicationsApi.createContact(applicationId, formData)
        setContacts(prev => [response.data, ...prev])
        toast.success('Contact added')
      }
      setDialogOpen(false)
      resetForm()
    } catch (error) {
      console.error('Failed to save contact:', error)
      toast.error('Failed to save contact')
    } finally {
      setSubmitting(false)
    }
  }

  const handleDelete = async (contactId: string) => {
    if (!confirm('Delete this contact?')) return
    try {
      await enhancedApplicationsApi.deleteContact(applicationId, contactId)
      setContacts(prev => prev.filter(c => c.id !== contactId))
      toast.success('Contact deleted')
    } catch (error) {
      console.error('Failed to delete contact:', error)
      toast.error('Failed to delete contact')
    }
  }

  const primaryContact = contacts.find(c => c.is_primary)
  const otherContacts = contacts.filter(c => !c.is_primary)

  if (loading) {
    return (
      <Card>
        <CardContent className="p-8">
          <div className="flex items-center justify-center">
            <Loader2 className="h-8 w-8 animate-spin text-primary-500" />
          </div>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card className="h-full flex flex-col">
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <User className="h-5 w-5 text-primary-500" />
              Contacts
            </CardTitle>
            <CardDescription>
              {contacts.length} contact{contacts.length !== 1 ? 's' : ''}
            </CardDescription>
          </div>
          <Button onClick={openCreateDialog} size="sm">
            <Plus className="h-4 w-4 mr-1" />
            Add Contact
          </Button>
        </div>
      </CardHeader>

      <CardContent className="flex-1 overflow-y-auto p-0">
        {contacts.length === 0 ? (
          <div className="p-8 text-center text-gray-500">
            <User className="h-12 w-12 mx-auto mb-4 text-gray-300" />
            <p className="mb-4">No contacts added yet</p>
            <Button onClick={openCreateDialog}>
              <Plus className="h-4 w-4 mr-1" />
              Add First Contact
            </Button>
          </div>
        ) : (
          <div className="divide-y divide-gray-100">
            {primaryContact && (
              <ContactCard
                contact={primaryContact}
                isPrimary={true}
                onEdit={openEditDialog}
                onDelete={handleDelete}
              />
            )}
            {otherContacts.length > 0 && (
              <>
                {primaryContact && <div className="px-4 py-2 text-xs font-medium text-gray-500 uppercase tracking-wider border-t">Other Contacts</div>}
                <div className="divide-y divide-gray-100">
                  {otherContacts.map(contact => (
                    <ContactCard
                      key={contact.id}
                      contact={contact}
                      isPrimary={false}
                      onEdit={openEditDialog}
                      onDelete={handleDelete}
                    />
                  ))}
                </div>
              </>
            )}
          </div>
        )}

        {/* Create/Edit Dialog */}
        <Dialog open={dialogOpen}>
          <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto" onOpenChange={setDialogOpen}>
            <DialogHeader>
              <DialogTitle>{editingContact ? 'Edit Contact' : 'Add Contact'}</DialogTitle>
              <DialogDescription>
                {editingContact ? 'Update contact information' : 'Add a new contact for this application'}
              </DialogDescription>
            </DialogHeader>
            <form onSubmit={handleSubmit}>
              <div className="grid gap-4 py-4">
                <div>
                  <Label htmlFor="name">Name *</Label>
                  <Input
                    id="name"
                    value={formData.name}
                    onChange={e => setFormData({ ...formData, name: e.target.value })}
                    required
                    placeholder="Full name"
                  />
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <Label htmlFor="email">Email</Label>
                    <Input
                      id="email"
                      type="email"
                      value={formData.email}
                      onChange={e => setFormData({ ...formData, email: e.target.value })}
                      placeholder="email@company.com"
                    />
                  </div>
                  <div>
                    <Label htmlFor="phone">Phone</Label>
                    <Input
                      id="phone"
                      value={formData.phone}
                      onChange={e => setFormData({ ...formData, phone: e.target.value })}
                      placeholder="+1 (555) 123-4567"
                    />
                  </div>
                </div>

                <div>
                  <Label htmlFor="linkedin_url">LinkedIn</Label>
                  <Input
                    id="linkedin_url"
                    value={formData.linkedin_url}
                    onChange={e => setFormData({ ...formData, linkedin_url: e.target.value })}
                    placeholder="https://linkedin.com/in/..."
                  />
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <Label htmlFor="title">Title</Label>
                    <Input
                      id="title"
                      value={formData.title}
                      onChange={e => setFormData({ ...formData, title: e.target.value })}
                      placeholder="Senior Engineering Manager"
                    />
                  </div>
                  <div>
                    <Label htmlFor="department">Department</Label>
                    <Input
                      id="department"
                      value={formData.department}
                      onChange={e => setFormData({ ...formData, department: e.target.value })}
                      placeholder="Engineering"
                    />
                  </div>
                </div>

                <div>
                  <Label htmlFor="contact_type">Contact Type</Label>
                  <Select
                    value={formData.contact_type}
                    onValueChange={v => setFormData({ ...formData, contact_type: v as ContactType })}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="Select type" />
                    </SelectTrigger>
                    <SelectContent>
                      {CONTACT_TYPES.map(({ value, label, icon: Icon }) => (
                        <SelectItem key={value} value={value}>
                          <div className="flex items-center gap-2">
                            <Icon className="h-4 w-4" />
                            {label}
                          </div>
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      id="is_primary"
                      checked={formData.is_primary}
                      onChange={e => setFormData({ ...formData, is_primary: e.target.checked })}
                      className="rounded border-gray-300 text-primary-500 focus:ring-primary-500"
                    />
                    <Label htmlFor="is_primary" className="cursor-pointer mb-0">Primary Contact</Label>
                  </div>
                  <div>
                    <Label htmlFor="contact_frequency_days">Follow-up Frequency (days)</Label>
                    <Input
                      id="contact_frequency_days"
                      type="number"
                      min="1"
                      value={formData.contact_frequency_days || ''}
                      onChange={e => setFormData({ ...formData, contact_frequency_days: e.target.value ? parseInt(e.target.value) : undefined })}
                      placeholder="e.g., 7"
                    />
                  </div>
                </div>

                <div>
                  <Label htmlFor="how_met">How You Met</Label>
                  <Input
                    id="how_met"
                    value={formData.how_met}
                    onChange={e => setFormData({ ...formData, how_met: e.target.value })}
                    placeholder="Applied via LinkedIn, Referral from John, etc."
                  />
                </div>

                <div>
                  <Label htmlFor="notes">Notes</Label>
                  <Textarea
                    id="notes"
                    value={formData.notes}
                    onChange={e => setFormData({ ...formData, notes: e.target.value })}
                    rows={3}
                    placeholder="Additional notes about this contact..."
                  />
                </div>
              </div>
              <DialogFooter>
                <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={submitting}>
                  {submitting ? <Loader2 className="h-4 w-4 animate-spin mr-1" /> : <span>{editingContact ? 'Save Changes' : 'Add Contact'}</span>}
                </Button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>
      </CardContent>
    </Card>
  )
}

interface ContactCardProps {
  contact: Contact
  isPrimary: boolean
  onEdit: (contact: Contact) => void
  onDelete: (contactId: string) => void
}

function ContactCard({ contact, isPrimary, onEdit, onDelete }: ContactCardProps) {
  const typeInfo = CONTACT_TYPES.find(t => t.value === contact.contact_type) || CONTACT_TYPES[CONTACT_TYPES.length - 1]

  return (
    <div className="p-4 hover:bg-gray-50">
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-3">
            <div className="flex-shrink-0 w-10 h-10 rounded-full bg-primary-100 flex items-center justify-center">
              <User className="h-5 w-5 text-primary-600" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h4 className="font-semibold text-gray-900 truncate">{contact.name}</h4>
                {isPrimary && (
                  <Badge variant="default" className="flex items-center gap-1">
                    <Star className="h-3 w-3" />
                    Primary
                  </Badge>
                )}
                <Badge variant="outline" className="flex items-center gap-1">
                  <typeInfo.icon className="h-3 w-3" />
                  {typeInfo.label}
                </Badge>
              </div>
              {contact.title && (
                <p className="text-sm text-gray-500 truncate">{contact.title}</p>
              )}
              {contact.department && (
                <p className="text-xs text-gray-400">{contact.department}</p>
              )}
            </div>
          </div>

          <div className="mt-3 flex flex-wrap gap-3 text-sm text-gray-600">
            {contact.email && (
              <a href={`mailto:${contact.email}`} className="flex items-center gap-1 hover:text-primary-600">
                <Mail className="h-3.5 w-3.5" />
                {contact.email}
              </a>
            )}
            {contact.phone && (
              <span className="flex items-center gap-1">
                <Phone className="h-3.5 w-3.5" />
                {contact.phone}
              </span>
            )}
            {contact.linkedin_url && (
              <a href={contact.linkedin_url} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1 hover:text-primary-600">
                <Linkedin className="h-3.5 w-3.5" />
                LinkedIn
              </a>
            )}
          </div>

          {contact.how_met && (
            <p className="mt-2 text-xs text-gray-500 bg-gray-50 p-2 rounded">
              <strong>Met via:</strong> {contact.how_met}
            </p>
          )}

          {contact.notes && (
            <p className="mt-2 text-xs text-gray-600 bg-gray-50 p-2 rounded line-clamp-2">
              {contact.notes}
            </p>
          )}

          {contact.next_contact_at && (
            <div className="mt-2 flex items-center gap-1 text-xs text-orange-600">
              <Calendar className="h-3.5 w-3.5" />
              <span>Next contact: {new Date(contact.next_contact_at).toLocaleDateString()}</span>
            </div>
          )}

          {contact.last_contacted_at && (
            <div className="mt-1 flex items-center gap-1 text-xs text-gray-400">
              <MessageSquare className="h-3.5 w-3.5" />
              <span>Last contacted: {new Date(contact.last_contacted_at).toLocaleDateString()}</span>
            </div>
          )}
        </div>

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon" className="h-8 w-8">
              <MoreVertical className="h-4 w-4" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onClick={() => onEdit(contact)}>
              <Edit2 className="h-4 w-4 mr-2" /> Edit
            </DropdownMenuItem>
            {!isPrimary && (
              <DropdownMenuItem onClick={() => { /* set as primary */ }} className="text-primary-600">
                <UserCheck className="h-4 w-4 mr-2" /> Set as Primary
              </DropdownMenuItem>
            )}
            <DropdownMenuSeparator />
            <DropdownMenuItem onClick={() => onDelete(contact.id)} className="text-red-600">
              <Trash2 className="h-4 w-4 mr-2" /> Delete
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </div>
  )
}