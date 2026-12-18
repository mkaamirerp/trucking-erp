from app.models.base import Base

from app.models.person_phone import PersonPhone
from app.models.truck import Truck
from app.models.trailer import Trailer
from app.models.equipment_attachment import DriverEquipmentDefault, EquipmentCurrentAttachment
from app.models.fleet_document import FleetDocument
from app.models.fleet_permit import FleetPermit

from app.models.people_document import PeopleDocument
from app.models.people_document_file import PeopleDocumentFile
from app.models.person import Person, PersonRole
from app.models.company_profile import CompanyProfile
from app.models.person_credential import PersonCredential
from app.models.person_application import PersonApplication  # noqa: F401
from app.models.application_access_token import ApplicationAccessToken  # noqa: F401  (agreement_signatures references it)
from app.models.agreement import AgreementSignature, CompensationAgreement, PayeeBankAccount, PersonTaxClaim  # noqa: F401
from app.models.people_document_upload_token import PeopleDocumentUploadToken  # noqa: F401
from app.models.person_work_details import PersonWorkDetails
from app.models.tenant_auth import TenantUser, TenantUserInvite
from app.models.payee import (
    Payee,
    CompensationProfile,
)
from app.models.broker import Broker, BrokerAlias, BrokerContact, BrokerDomain, BrokerKnownSender
from app.models.customs_broker import CustomsBroker, CustomsBrokerContact, LoadCustomsSnapshot
from app.models.load import Load, LoadStop, LoadStopAction, LoadNote
from app.models.load_workspace_draft import LoadWorkspaceDraft
from app.models.load_commercial_evidence import LoadCommercialEvidence
from app.models.load_pod_evidence import LoadPodEvidence
from app.models.pay import LoadPodReview, PayRun, PayStatement, PayStatementLine, TripMiles, WorkHours
from app.models.load_custody_event import LoadCustodyEvent
from app.models.terminal import Terminal
from app.models.extraction_field_learning import ExtractionFieldLearningEvent
from app.models.platform_extraction_learning import PlatformExtractionSanitizedPattern
from app.models.dispatch_trip import TenantDispatchNumbering, DispatchTrip
from app.models.tenant_load_number_period import TenantLoadNumberPeriod
from app.models.trip import Trip, TripLoad
from app.models.future_movement_plan import FutureMovementPlan, FutureMovementPlanLoad
from app.models.load_dispatch_instruction import LoadDispatchInstruction

# Platform models (B3 onboarding)
from app.models.platform import (
    PlatformTenant,
    PlatformUser,
    PlatformSubscription,
    PlatformOTPToken,
    PlatformSecurityEvent,
    PlatformOnboardingPayload,
    ReservedSlug,
)
from app.models.global_booking_broker import (
    GlobalBookingBroker,
    GlobalBookingBrokerAlias,
    GlobalBookingBrokerAuditEvent,
    GlobalBookingBrokerDomain,
    GlobalBookingBrokerDuplicateCandidate,
    GlobalBookingBrokerKnownSender,
    GlobalBookingBrokerMergePreview,
)
from app.models.platform_admin import PlatformAdmin
from app.models.platform_integration import TenantIntegrationSecret
from app.models.email_mailbox import TenantEmailMailbox
from app.models.tenant_email_account import TenantEmailAccount
from app.models.tenant_company_email import TenantCompanyEmailMapping, TenantCompanyMailbox, TenantCompanyMailboxAccess
from app.models.whatsapp import WhatsAppAccount, WhatsAppMessage
from app.models.email_ingestion import EmailThread, EmailMessage
from app.models.email_intake_review import EmailIntakeReview, EmailIntakeReviewEvent
from app.models.email_attachment import EmailMessageAttachment
from app.models.email_intake_qr_extraction import EmailIntakeQrExtraction
from app.models.domain_event_outbox import DomainEventOutbox
from app.models.fuel import (
    FuelCardAccountAssignment,
    FuelExtractionCorrection,
    FuelOwnerOperatorPricingRule,
    FuelProviderConnection,
    FuelSourceBatch,
    FuelSourceControl,
    FuelTransaction,
)
from app.models.truck_history import TruckOwnershipHistory, TruckUnitNumberHistory
from app.models.trailer_history import TrailerUnitNumberHistory
from app.models.toll import (
    TollFileSourceRow,
    TollManualEntryStage,
    TollPdfReviewFieldCorrection,
    TollPdfReviewRow,
    TollPdfStatementReview,
    TollSourceBatch,
    TollTransaction,
)

