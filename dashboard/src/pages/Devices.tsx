import { useState, useCallback } from 'react'
import { Plus, Trash2, Cpu, Key, AlertCircle, CheckCircle2, Download } from 'lucide-react'
import { formatDistanceToNow, parseISO } from 'date-fns'
import { useApi } from '../hooks/useApi'
import { api } from '../services/api'
import type { Device, DeviceCreate, TableColumn } from '../types'
import { Card } from '../components/ui/Card'
import { Table } from '../components/ui/Table'
import { Button } from '../components/ui/Button'
import { Modal } from '../components/ui/Modal'
import { Badge } from '../components/ui/Badge'
import { DevModeBanner } from '../components/ui/DevModeBanner'

const IS_DEV = import.meta.env.DEV

export function Devices() {
  const [modalOpen, setModalOpen] = useState(false)
  const [deleteId, setDeleteId] = useState<number | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  // Form state
  const [name, setName] = useState('')
  const [publicKey, setPublicKey] = useState('')
  const [description, setDescription] = useState('')
  const [generatedPrivKey, setGeneratedPrivKey] = useState('')

  const fetchDevices = useCallback(
    async (_signal: AbortSignal) => {
      const res = await api.devices.list()
      return res.items
    },
    [],
  )

  const { data: devices, loading, refetch } = useApi<Device[]>(fetchDevices)

  const handleOpenAddModal = () => {
    setName('')
    setPublicKey('')
    setDescription('')
    setGeneratedPrivKey('')
    setErrorMessage(null)
    setModalOpen(true)
  }

  const handleAutoGenerateKeys = async () => {
    try {
      const res = await api.devices.keygen()
      setPublicKey(res.public_key)
      setGeneratedPrivKey(res.private_key)
    } catch (err: any) {
      setErrorMessage('Could not auto-generate keys: ' + (err.message || String(err)))
    }
  }

  const handleDownloadConfig = async (device: Device) => {
    try {
      const confText = await api.devices.getConfig(device.id)
      const blob = new Blob([confText], { type: 'text/plain;charset=utf-8' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${device.name.toLowerCase().replace(/[^a-z0-9_-]/g, '_')}.conf`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      URL.revokeObjectURL(url)
    } catch (err: any) {
      alert(err.message || 'Failed to download configuration')
    }
  }

  const handleCreateDevice = async (e: React.FormEvent) => {
    e.preventDefault()
    setErrorMessage(null)

    if (!name.trim()) {
      setErrorMessage('Device name is required')
      return
    }
    if (!publicKey.trim() || publicKey.trim().length !== 44) {
      setErrorMessage('Valid WireGuard public key (44 base64 characters) is required')
      return
    }

    try {
      setSubmitting(true)
      const payload: DeviceCreate = {
        name: name.trim(),
        public_key: publicKey.trim(),
        description: description.trim() || undefined,
      }
      await api.devices.create(payload)
      setModalOpen(false)
      await refetch()
    } catch (err: any) {
      setErrorMessage(err.response?.data?.detail || err.message || 'Failed to register device')
    } finally {
      setSubmitting(false)
    }
  }

  const handleDeleteDevice = async () => {
    if (deleteId === null) return
    try {
      setSubmitting(true)
      await api.devices.delete(deleteId)
      setDeleteId(null)
      await refetch()
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to revoke device')
    } finally {
      setSubmitting(false)
    }
  }

  const columns: TableColumn<Device>[] = [
    {
      key: 'name',
      header: 'Device Name',
      render: (row) => (
        <div>
          <div className="font-semibold text-slate-100 flex items-center gap-1.5">
            <Cpu className="h-4 w-4 text-cyan-400" />
            {row.name}
          </div>
          {row.description && (
            <div className="text-xs text-slate-400 mt-0.5">{row.description}</div>
          )}
        </div>
      ),
    },
    {
      key: 'vpn_ip',
      header: 'Assigned VPN IP',
      render: (row) => (
        <span className="font-mono text-xs text-cyan-300 bg-cyan-950/60 px-2.5 py-1 rounded border border-cyan-800/40">
          {row.vpn_ip}
        </span>
      ),
    },
    {
      key: 'public_key',
      header: 'WireGuard Public Key',
      render: (row) => (
        <span className="font-mono text-xs text-slate-400 bg-primary-800 px-2 py-0.5 rounded">
          {row.public_key.slice(0, 18)}...
        </span>
      ),
    },
    {
      key: 'is_active',
      header: 'Status',
      render: (row) => (
        <Badge variant={row.is_active ? 'connected' : 'disconnected'}>
          {row.is_active ? 'Authorized' : 'Revoked'}
        </Badge>
      ),
    },
    {
      key: 'created_at',
      header: 'Registered',
      render: (row) => (
        <span className="text-xs text-slate-400">
          {row.created_at ? formatDistanceToNow(parseISO(row.created_at), { addSuffix: true }) : '—'}
        </span>
      ),
    },
    {
      key: 'id',
      header: 'Actions',
      render: (row) => (
        <div className="flex items-center gap-1.5">
          <button
            onClick={() => handleDownloadConfig(row)}
            className="text-cyan-400 hover:text-cyan-300 transition-colors p-1.5 rounded hover:bg-cyan-950/50"
            title="Download WireGuard .conf profile"
          >
            <Download className="h-4 w-4" />
          </button>
          <button
            onClick={() => setDeleteId(row.id)}
            className="text-red-400 hover:text-red-300 transition-colors p-1.5 rounded hover:bg-red-950/50"
            title="Revoke device access"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      {IS_DEV && <DevModeBanner />}

      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-100">Authorized Device Management</h2>
          <p className="text-sm text-slate-400">
            Register new client devices or revoke VPN network access
          </p>
        </div>
        <Button variant="primary" size="sm" onClick={handleOpenAddModal}>
          <Plus className="mr-1.5 h-4 w-4" />
          Add Device
        </Button>
      </div>

      <Card title="Registered Devices">
        <Table<Device>
          columns={columns}
          data={devices ?? []}
          loading={loading}
          emptyMessage="No devices currently registered. Click 'Add Device' to enroll a client."
        />
      </Card>

      {/* Add Device Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Register New VPN Device"
      >
        <form onSubmit={handleCreateDevice} className="space-y-4">
          {errorMessage && (
            <div className="p-3 bg-red-950/50 border border-red-800 rounded-lg text-red-200 text-xs flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0 text-red-400" />
              <span>{errorMessage}</span>
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300 mb-1">
              Device Name
            </label>
            <input
              type="text"
              placeholder="e.g. Work-Laptop-Win11"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full bg-primary-950 border border-primary-700/70 rounded-lg px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-500"
              required
            />
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300">
                WireGuard Public Key
              </label>
              <button
                type="button"
                onClick={handleAutoGenerateKeys}
                className="text-xs text-cyan-400 hover:text-cyan-300 font-medium underline flex items-center gap-1 cursor-pointer"
              >
                <Key className="h-3 w-3" /> Auto-Generate Key Pair
              </button>
            </div>
            <input
              type="text"
              placeholder="e.g. 1A2B3C4D5E6F...= (44 base64 characters)"
              value={publicKey}
              onChange={(e) => setPublicKey(e.target.value)}
              className="w-full font-mono bg-primary-950 border border-primary-700/70 rounded-lg px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-500"
              required
            />
            {generatedPrivKey ? (
              <div className="mt-2.5 p-2.5 bg-emerald-950/60 border border-emerald-700/60 rounded-lg text-xs space-y-1.5">
                <span className="text-emerald-300 font-semibold flex items-center gap-1">
                  <CheckCircle2 className="h-3.5 w-3.5" /> Client Keypair Generated Successfully
                </span>
                <div className="text-[11px] text-slate-300">
                  <span className="text-slate-400 block mb-0.5">Your Private Key (save this):</span>
                  <code className="font-mono text-emerald-200 block break-all select-all bg-emerald-950 p-1 rounded border border-emerald-800">
                    {generatedPrivKey}
                  </code>
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-500 mt-1">
                Generated by WireGuard client on the device. Never enter a private key in the field above!
              </p>
            )}
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300 mb-1">
              Description (Optional)
            </label>
            <textarea
              rows={2}
              placeholder="e.g. Primary Windows workstation at home office"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full bg-primary-950 border border-primary-700/70 rounded-lg px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-500"
            />
          </div>

          <div className="flex justify-end gap-3 pt-3">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setModalOpen(false)}
              disabled={submitting}
            >
              Cancel
            </Button>
            <Button type="submit" variant="primary" loading={submitting}>
              Enroll Device
            </Button>
          </div>
        </form>
      </Modal>

      {/* Revoke Confirmation Modal */}
      <Modal
        open={deleteId !== null}
        onClose={() => setDeleteId(null)}
        title="Revoke Device Access"
      >
        <div className="space-y-4">
          <p className="text-sm text-slate-300">
            Are you sure you want to revoke network access for this device? This will
            immediately remove its public key from WireGuard and terminate any active sessions.
          </p>
          <div className="flex justify-end gap-3 pt-2">
            <Button
              variant="secondary"
              onClick={() => setDeleteId(null)}
              disabled={submitting}
            >
              Cancel
            </Button>
            <Button
              variant="danger"
              onClick={handleDeleteDevice}
              loading={submitting}
            >
              Revoke Device
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  )
}
