"""Bind explicit signed loss support without modifying the frozen magnitude-only backend."""
from dataclasses import dataclass
from g4_loss_backend import LossBackend, NativeDissipativePlant, NativePlant, ct, I, D, np, ptr, array, canonical_hash


LAW = 'signed_two_speed_nonnegative_core_continuous_zero_drag_v1'


@dataclass(frozen=True)
class SignedLossSpec:
    temperatures_C: tuple
    id_A: tuple
    iq_A: tuple
    omega_rad_s: tuple
    values_W: object
    regularization_rad_s: float
    source_metadata: dict
    # The software port cannot issue a physical release by itself.
    physical_dynamic_map_accepted: bool = False
    low_speed_law: str = LAW

    def to_dict(self):
        return dict(schema='B_G4_SIGNED_PASSIVE_LOSS_GRID_V2',
            temperatures_C=list(self.temperatures_C), id_A=list(self.id_A), iq_A=list(self.iq_A),
            omega_rad_s=list(self.omega_rad_s), values_W=np.asarray(self.values_W).tolist(),
            regularization_rad_s=self.regularization_rad_s, source_metadata=self.source_metadata,
            low_speed_law=self.low_speed_law, physical_dynamic_map_accepted=self.physical_dynamic_map_accepted,
            MovingTorque_consumed_by_plant=False, core_auxiliary_coupled_back_to_field=False,
            static_coenergy_excludes_rotating_dissipation=True)


class SignedLossBackend(LossBackend):
    def __init__(self, dll):
        super().__init__(dll)
        factory = self.lib.g4_loss_create_signed
        factory.argtypes = [I,D,D,ct.c_double]; factory.restype = ct.c_void_p


class NativeSignedLoss:
    def __init__(self, backend, spec):
        self.backend = backend; self.spec = spec; self.handle = None
        if not isinstance(spec,SignedLossSpec) or spec.low_speed_law != LAW:
            raise ValueError('EXPLICIT_SIGNED_LOSS_SPEC_REQUIRED')
        if spec.physical_dynamic_map_accepted:
            raise ValueError('PHYSICAL_GRID_RELEASE_NOT_IMPLEMENTED_WITHOUT_NATIVE_ACCEPTANCE')
        self.content_sha256 = canonical_hash(spec.to_dict())
        axes = [array(v) for v in (spec.temperatures_C,spec.id_A,spec.iq_A,spec.omega_rad_s)]
        if any(a.ndim != 1 for a in axes):
            raise ValueError('LOSS_AXES_MUST_BE_VECTORS')
        dims = np.array([a.size for a in axes],dtype=np.int32)
        supported = array(spec.values_W,tuple(dims)+(3,))
        self.handle = backend.lib.g4_loss_create_signed(dims.ctypes.data_as(I),ptr(np.concatenate(axes)),ptr(supported),spec.regularization_rad_s)
        if not self.handle:
            raise ValueError(backend.error())

    def close(self):
        if self.handle:
            self.backend.lib.g4_loss_destroy(self.handle); self.handle = None

    def __del__(self): self.close()

    def evaluate(self,T,id_A,iq_A,omega_rad_s):
        z = array([T,id_A,iq_A,omega_rad_s]); out = np.zeros(4)
        self.backend.check(self.backend.lib.g4_loss_evaluate(self.handle,ptr(z),ptr(out)))
        return out


class NativeSignedLossPlant(NativeDissipativePlant):
    def __init__(self,backend,plant,losses):
        self.handle = None
        if len(losses) != 3:
            raise ValueError('THREE_SIGNED_LOSS_SPECS_REQUIRED')
        self.backend = backend; self.base = NativePlant(backend,plant); self.contract = plant
        self.losses = [NativeSignedLoss(backend,l) for l in losses]
        self.handle = backend.lib.g4_loss_plant_create(self.base.handle,*[l.handle for l in self.losses])
        if not self.handle:
            raise ValueError(backend.error())
