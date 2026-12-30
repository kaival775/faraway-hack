import React, { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import axios from 'axios'
import { ArrowRight, Lock } from 'lucide-react'

const EMPTY_FORM = {
  first_name: '',
  middle_name: '',
  last_name: '',
  dob: '',
  gender: '',
  father_name: '',
  mother_name: '',
  phone: '',
  address: '',
  city: '',
  state: '',
  pincode: '',
  aadhaar_last4: '',
  pan_number: '',
  passport_number: '',
  voter_id: '',
  highest_qualification: '',
  college: '',
  university: '',
  year_of_passing: '',
}

const ProfileSetup = ({ user, showToast }) => {
  const [form, setForm] = useState(EMPTY_FORM)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const navigate = useNavigate()

  useEffect(() => {
    loadProfile()
  }, [])

  const loadProfile = async () => {
    try {
      const response = await axios.get('/auth/profile')
      const data = response.data?.data || {}
      const basic = data.basic_info || {}
      const contact = data.contact || {}
      const identity = data.identity || {}
      const education = data.education || {}

      setForm({
        first_name: basic.first_name || '',
        middle_name: basic.middle_name || '',
        last_name: basic.last_name || '',
        dob: basic.dob || '',
        gender: basic.gender || '',
        father_name: basic.father_name || '',
        mother_name: basic.mother_name || '',
        phone: contact.phone || basic.phone || user?.phone || '',
        address: contact.address || basic.address || '',
        city: contact.city || basic.city || '',
        state: contact.state || basic.state || '',
        pincode: contact.pincode || basic.pincode || '',
        aadhaar_last4: identity.aadhaar_last4 || '',
        pan_number: identity.pan_number || '',
        passport_number: identity.passport_number || '',
        voter_id: identity.voter_id || '',
        highest_qualification: education.highest_qualification || '',
        college: education.college || '',
        university: education.university || '',
        year_of_passing: education.year_of_passing || '',
      })
    } catch (error) {
      showToast('Could not load saved profile — starting blank', 'warning')
    } finally {
      setLoading(false)
    }
  }

  const updateField = (key) => (e) => {
    setForm((prev) => ({ ...prev, [key]: e.target.value }))
  }

  const handleSave = async (e) => {
    e.preventDefault()
    setSaving(true)
    try {
      const fullName = [form.first_name, form.middle_name, form.last_name]
        .map((s) => s.trim())
        .filter(Boolean)
        .join(' ')

      const payload = {
        basic_info: {
          ...(fullName ? { full_name: fullName } : {}),
          first_name: form.first_name.trim(),
          middle_name: form.middle_name.trim(),
          last_name: form.last_name.trim(),
          dob: form.dob.trim(),
          gender: form.gender.trim(),
          father_name: form.father_name.trim(),
          mother_name: form.mother_name.trim(),
        },
        contact: {
          email: user?.email || '',
          phone: form.phone.trim(),
          address: form.address.trim(),
          city: form.city.trim(),
          state: form.state.trim(),
          pincode: form.pincode.trim(),
        },
        identity: {
          aadhaar_last4: form.aadhaar_last4.replace(/\D/g, '').slice(-4),
          pan_number: form.pan_number.trim().toUpperCase(),
          passport_number: form.passport_number.trim().toUpperCase(),
          voter_id: form.voter_id.trim().toUpperCase(),
        },
        education: {
          highest_qualification: form.highest_qualification.trim(),
          college: form.college.trim(),
          university: form.university.trim(),
          year_of_passing: form.year_of_passing.trim(),
        },
      }

      const res = await axios.post('/auth/profile', payload)
      if (res.data?.success) {
        showToast(res.data.message || 'Profile saved & encrypted securely', 'success')
        navigate('/dashboard')
      } else {
        showToast(res.data?.message || 'No valid fields to save', 'warning')
      }
    } catch (error) {
      const detail = error.response?.data?.detail
      const msg = typeof detail === 'string'
        ? detail
        : detail?.message || 'Failed to save profile'
      showToast(msg, 'error')
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <div className="loading-overlay">
        <div className="spinner"></div>
        <p className="loading-text">Decrypting your profile...</p>
      </div>
    )
  }

  return (
    <div className="view active">
      <div className="page-container" style={{ maxWidth: '800px' }}>
        <div className="page-hero">
          <h2>Complete Your Profile</h2>
          <p>Used to automatically fill any form. Sensitive fields are AES-256 encrypted at rest.</p>
        </div>

        <div className="glass-card">
          <form onSubmit={handleSave} className="profile-form">
            {/* ── Personal Info ── */}
            <div className="profile-section">
              <div className="profile-section-header">
                <h3>Personal Information</h3>
              </div>
              <div className="form-grid">
                <div className="form-group">
                  <label htmlFor="firstName">First Name</label>
                  <input type="text" id="firstName" value={form.first_name} onChange={updateField('first_name')} placeholder="Aarav" />
                </div>
                <div className="form-group">
                  <label htmlFor="middleName">Middle Name</label>
                  <input type="text" id="middleName" value={form.middle_name} onChange={updateField('middle_name')} placeholder="Optional" />
                </div>
                <div className="form-group">
                  <label htmlFor="lastName">Last Name</label>
                  <input type="text" id="lastName" value={form.last_name} onChange={updateField('last_name')} placeholder="Sharma" />
                </div>
                <div className="form-group">
                  <label htmlFor="dob">Date of Birth</label>
                  <input type="date" id="dob" value={form.dob} onChange={updateField('dob')} />
                </div>
                <div className="form-group">
                  <label htmlFor="gender">Gender</label>
                  <select id="gender" value={form.gender} onChange={updateField('gender')}>
                    <option value="">Select...</option>
                    <option value="male">Male</option>
                    <option value="female">Female</option>
                    <option value="other">Other</option>
                  </select>
                </div>
                <div className="form-group">
                  <label htmlFor="fatherName">Father&apos;s Name</label>
                  <input type="text" id="fatherName" value={form.father_name} onChange={updateField('father_name')} placeholder="Optional" />
                </div>
              </div>
            </div>

            {/* ── Contact Info ── */}
            <div className="profile-section">
              <div className="profile-section-header">
                <h3>Contact Details</h3>
              </div>
              <div className="form-grid">
                <div className="form-group">
                  <label htmlFor="email">Email</label>
                  <input type="email" id="email" value={user?.email || ''} disabled />
                </div>
                <div className="form-group">
                  <label htmlFor="phone">Phone Number</label>
                  <input type="tel" id="phone" value={form.phone} onChange={updateField('phone')} placeholder="10-digit mobile" />
                </div>
                <div className="form-group full-width">
                  <label htmlFor="address">Full Residential Address</label>
                  <textarea id="address" value={form.address} onChange={updateField('address')} placeholder="Flat/House No., Street, Area..." rows={3}></textarea>
                </div>
                <div className="form-group">
                  <label htmlFor="city">City</label>
                  <input type="text" id="city" value={form.city} onChange={updateField('city')} />
                </div>
                <div className="form-group">
                  <label htmlFor="state">State</label>
                  <input type="text" id="state" value={form.state} onChange={updateField('state')} />
                </div>
                <div className="form-group">
                  <label htmlFor="pincode">PIN Code</label>
                  <input type="text" id="pincode" value={form.pincode} onChange={updateField('pincode')} maxLength={6} placeholder="400001" />
                </div>
              </div>
            </div>

            {/* ── Identity Docs ── */}
            <div className="profile-section">
              <div className="profile-section-header">
                <h3>Identity Document Numbers</h3>
              </div>
              <p className="step-desc" style={{ marginTop: '-1rem', paddingLeft: '0.85rem' }}>
                Only the last 4 digits of Aadhaar are stored for privacy. PAN is encrypted at rest.
              </p>
              <div className="form-grid">
                <div className="form-group">
                  <label htmlFor="aadhaar">
                    Aadhaar (Last 4 digits) <span className="field-sensitive-tag"><Lock size={12} style={{ display: 'inline', verticalAlign: 'middle', marginRight: '2px' }} /> Privacy-safe</span>
                  </label>
                  <input type="text" id="aadhaar" value={form.aadhaar_last4} onChange={updateField('aadhaar_last4')} placeholder="1234" maxLength={12} />
                </div>
                <div className="form-group">
                  <label htmlFor="pan">
                    PAN Number <span className="field-sensitive-tag"><Lock size={12} style={{ display: 'inline', verticalAlign: 'middle', marginRight: '2px' }} /> Encrypted</span>
                  </label>
                  <input type="text" id="pan" value={form.pan_number} onChange={updateField('pan_number')} placeholder="ABCDE1234F" maxLength={10} />
                </div>
                <div className="form-group">
                  <label htmlFor="passport">Passport Number</label>
                  <input type="text" id="passport" value={form.passport_number} onChange={updateField('passport_number')} placeholder="Optional" />
                </div>
                <div className="form-group">
                  <label htmlFor="voterId">Voter ID</label>
                  <input type="text" id="voterId" value={form.voter_id} onChange={updateField('voter_id')} placeholder="Optional" />
                </div>
              </div>
            </div>

            {/* ── Education ── */}
            <div className="profile-section">
              <div className="profile-section-header">
                <h3>Education</h3>
              </div>
              <div className="form-grid">
                <div className="form-group">
                  <label htmlFor="qualification">Highest Qualification</label>
                  <input type="text" id="qualification" value={form.highest_qualification} onChange={updateField('highest_qualification')} placeholder="e.g. B.Tech, Diploma" />
                </div>
                <div className="form-group">
                  <label htmlFor="college">College / Institution</label>
                  <input type="text" id="college" value={form.college} onChange={updateField('college')} />
                </div>
                <div className="form-group">
                  <label htmlFor="university">University / Board</label>
                  <input type="text" id="university" value={form.university} onChange={updateField('university')} />
                </div>
                <div className="form-group">
                  <label htmlFor="yearPassing">Year of Passing</label>
                  <input type="text" id="yearPassing" value={form.year_of_passing} onChange={updateField('year_of_passing')} maxLength={4} placeholder="2026" />
                </div>
              </div>
            </div>

            <div className="form-actions" style={{ marginTop: '2rem' }}>
              <button type="button" className="btn btn-outline" onClick={() => navigate('/dashboard')} disabled={saving}>
                Cancel
              </button>
              <button type="submit" className="btn btn-primary" disabled={saving}>
                {saving ? 'Saving...' : <span style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>Save Profile <ArrowRight size={16} /></span>}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  )
}

export default ProfileSetup
