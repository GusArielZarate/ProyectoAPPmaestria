export const ROLE: Record<string, string> = {
  admin: 'Administrador', coordinator: 'Coordinador de Programa', tutor: 'Tutor', applicant: 'Postulante', system: 'Sistema',
};
export const RISK: Record<string, string> = { low: 'Bajo', medium: 'Medio', high: 'Alto' };
export const ENROLLMENT_STATUS: Record<string, string> = {
  enrolled: 'Inscrito', in_progress: 'En curso', approved: 'Aprobado', failed: 'No aprobado', withdrawn: 'Retirado',
};
export const CALL_STATUS: Record<string, string> = { draft: 'Borrador', open: 'Abierta', closed: 'Cerrada' };
export const ACTIVITY_TYPE: Record<string, string> = { activity: 'Actividad', project: 'Proyecto', exam: 'Examen' };
export const ACTIVITY_STATUS: Record<string, string> = {
  approved: 'Aprobada', submitted: 'En revisión', rejected: 'Rechazada', not_submitted: 'Sin entregar',
};
export const EVIDENCE_STATUS: Record<string, string> = { pending: 'En revisión', approved: 'Aprobada', rejected: 'Rechazada' };
export const CONTACT_TYPE: Record<string, string> = {
  phone: 'Llamada telefónica', email: 'Correo electrónico', whatsapp: 'WhatsApp', video: 'Videoconferencia',
  in_person: 'Reunión presencial',
};
export const CONTACT_RESULT: Record<string, string> = {
  contacted: 'Contactado', no_answer: 'Sin respuesta', rescheduled: 'Reprogramado', wrong_contact: 'Datos de contacto erróneos',
};
export const CASE_STATUS: Record<string, string> = { open: 'Abierto', in_progress: 'En gestión', closed: 'Cerrado' };
export const COMPLIANCE: Record<string, string> = {
  on_time: 'A tiempo', late: 'Tardía', overdue: 'Vencida', upcoming: 'Por vencer',
};
export const entries = (m: Record<string, string>) => Object.entries(m).map(([value, label]) => ({ value, label }));
