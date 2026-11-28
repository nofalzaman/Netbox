"""White-box unit tests for the placement business-rule module (NetBox dcim):
   Rack.units, Rack.get_available_units, Rack.clean, Device.clean (rack/face/position block).
   Test IDs map to docs/06_whitebox_mcc_mcdc.md."""
import decimal
from django.core.exceptions import ValidationError
from django.test import TestCase
from dcim.models import Site, Location, Manufacturer, DeviceType, DeviceRole, Rack, RackType, Device

D = decimal.Decimal
_N = [0]
def nxt():
    _N[0] += 1; return _N[0]
def fields(exc): return set(exc.exception.message_dict.keys())

class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.site = Site.objects.create(name='S1', slug='s1')
        cls.site2 = Site.objects.create(name='S2', slug='s2')
        cls.loc = Location.objects.create(name='L1', slug='l1', site=cls.site)
        cls.loc_b = Location.objects.create(name='L2', slug='l2', site=cls.site)
        cls.loc_s2 = Location.objects.create(name='L3', slug='l3', site=cls.site2)
        cls.mf = Manufacturer.objects.create(name='M', slug='m')
        mk = lambda m, h, **k: DeviceType.objects.create(manufacturer=cls.mf, model=m, slug=m.lower(), u_height=h, **k)
        cls.t2 = mk('T2', 2)                                  # full depth 2U (default)
        cls.t2half = mk('T2H', 2, is_full_depth=False)
        cls.t1 = mk('T1', 1)
        cls.t0 = mk('T0', 0)
        cls.tchild = mk('TC', 0, subdevice_role='child')
        cls.tex = mk('TEX', 1, exclude_from_utilization=True)
        cls.role = DeviceRole.objects.create(name='R', slug='r')

    def rack(self, h=12, **kw):
        return Rack.objects.create(name=f'rk{nxt()}', site=self.site, u_height=h, **kw)

    def dev(self, rack, pos, face='front', dtype=None, **kw):
        return Device.objects.create(name=f'd{nxt()}', device_type=dtype or self.t2, role=self.role, site=rack.site, rack=rack, position=pos, face=face, **kw)

    def newdev(self, rack=None, pos=None, face=None, dtype=None, site=None, **kw):
        return Device(name='new', device_type=dtype or self.t2, role=self.role, site=site or self.site, rack=rack, position=pos, face=face, **kw)

# ---------------------------------------------------------------- Rack.units
class RackUnits(Base):
    def test_UT_UNITS_01_descending_default(self):
        u = list(self.rack(2).units); self.assertEqual(u, [D('2.5'), D(2), D('1.5'), D(1)])
    def test_UT_UNITS_02_ascending_desc_units(self):
        u = list(self.rack(2, desc_units=True).units); self.assertEqual(u, [D(1), D('1.5'), D(2), D('2.5')])
    def test_UT_UNITS_03_starting_unit_offset(self):
        u = list(self.rack(2, starting_unit=5).units); self.assertEqual(u[0], D('6.5')); self.assertEqual(u[-1], D(5))

    def test_UT_UNITS_04_odd_height_counts_every_half_unit(self):
        # kills racks:504 Add->BitOr / Add->BitXor (u_height + starting_unit): 3|1 = 3 and 3^1 = 2, but 3+1 = 4
        u = list(self.rack(3, desc_units=True).units); self.assertEqual(len(u), 6); self.assertEqual(u[0], D(1)); self.assertEqual(u[-1], D('3.5'))   # ascending branch
        d = list(self.rack(3).units); self.assertEqual(len(d), 6); self.assertEqual(d[0], D('3.5'))                                              # descending branch

# ------------------------------------------------- Rack.get_available_units
class AvailableUnits(Base):
    def test_UT_AU_01_empty_rack_2u(self):
        a = self.rack(12).get_available_units(u_height=2)
        self.assertEqual(a[0], D(1)); self.assertEqual(a[-1], D(11))   # ascending; U11 is the highest start for a 2U device
        self.assertNotIn(D(12), a); self.assertNotIn(D('11.5'), a); self.assertIn(D('10.5'), a)
    def test_UT_AU_02_default_u_height_1(self):
        self.assertIn(D(12), self.rack(12).get_available_units())
    # Decision d = (rack_face is None) A or (d.face == rack_face) B or (device.is_full_depth) C
    # MC/DC set (independent-effect pairs vs base FFF): FFF, TFF, FTF, FFT ; each checks whether U10-11 stay free
    def _free(self, rk, face):
        return D(10) in rk.get_available_units(u_height=2, rack_face=face)
    def test_UT_AU_MCDC_FFF_other_face_half_depth_keeps_unit_free(self):
        rk = self.rack(); self.dev(rk, 10, 'rear', self.t2half); self.assertTrue(self._free(rk, 'front'))   # A=F B=F C=F -> not blocking
    def test_UT_AU_MCDC_TFF_face_none_blocks(self):
        rk = self.rack(); self.dev(rk, 10, 'rear', self.t2half); self.assertFalse(self._free(rk, None))      # A=T
    def test_UT_AU_MCDC_FTF_same_face_blocks(self):
        rk = self.rack(); self.dev(rk, 10, 'front', self.t2half); self.assertFalse(self._free(rk, 'front')) # B=T
    def test_UT_AU_MCDC_FFT_full_depth_blocks_other_face(self):
        rk = self.rack(); self.dev(rk, 10, 'rear', self.t2); self.assertFalse(self._free(rk, 'front'))      # C=T
    def test_UT_AU_MCDC_TFT_and_FTT_remaining_feasible_rows(self):
        rk = self.rack(); self.dev(rk, 10, 'rear', self.t2); self.assertFalse(self._free(rk, None))          # TFT
        rk2 = self.rack(); self.dev(rk2, 10, 'front', self.t2); self.assertFalse(self._free(rk2, 'front'))  # FTT
    def test_UT_AU_03_exclude_device_frees_its_units(self):
        rk = self.rack(); d = self.dev(rk, 10)
        self.assertNotIn(D(10), rk.get_available_units(u_height=2)); self.assertIn(D(10), rk.get_available_units(u_height=2, exclude=[d.pk]))
    def test_UT_AU_04_ignore_excluded_devices(self):
        rk = self.rack(); self.dev(rk, 5, dtype=self.tex)
        self.assertNotIn(D(5), rk.get_available_units()); self.assertIn(D(5), rk.get_available_units(ignore_excluded_devices=True))
    def test_UT_AU_05_overlapping_devices_do_not_crash(self):
        rk = self.rack(); self.dev(rk, 4); self.dev(rk, 4, 'rear', self.t1)  # already-overlapping data (ValueError branch)
        self.assertNotIn(D(4), rk.get_available_units())
    def test_UT_AU_06_gap_too_small_for_height(self):
        rk = self.rack(4); self.dev(rk, 2, dtype=self.t1)  # U2 taken -> 2U free only at 3 (3-4)
        self.assertEqual(sorted(rk.get_available_units(u_height=2)), [D(3)])

# ----------------------------------------------------------------- Rack.clean
class RackClean(Base):
    def test_UT_RC_01_valid(self): self.rack().clean()
    # decision: site_id and location_id and location.site_id != site_id  (MC/DC: 3 pairs)
    def test_UT_RC_LOC_TTT_location_other_site_rejected(self):
        with self.assertRaises(ValidationError): Rack(name='x', site=self.site, location=self.loc_s2, u_height=5).clean()
    def test_UT_RC_LOC_TTF_same_site_ok(self): Rack(name='x', site=self.site, location=self.loc, u_height=5).clean()
    def test_UT_RC_LOC_TFx_no_location_ok(self): Rack(name='x', site=self.site, u_height=5).clean()
    def test_UT_RC_LOC_FTx_no_site_id(self):
        Rack(name='x', location=self.loc, u_height=5).clean()  # site_id None -> first condition false
    # decision: any(outer dims) and not outer_unit
    def test_UT_RC_DIM_TT_dimension_without_unit(self):
        with self.assertRaises(ValidationError): Rack(name='x', site=self.site, u_height=5, outer_width=600).clean()
    def test_UT_RC_DIM_TF_dimension_with_unit(self): Rack(name='x', site=self.site, u_height=5, outer_width=600, outer_unit='mm').clean()
    def test_UT_RC_DIM_FT_no_dimension(self): Rack(name='x', site=self.site, u_height=5).clean()
    # decision: max_weight and not weight_unit
    def test_UT_RC_WT_TT(self):
        with self.assertRaises(ValidationError): Rack(name='x', site=self.site, u_height=5, max_weight=100).clean()
    def test_UT_RC_WT_TF(self): Rack(name='x', site=self.site, u_height=5, max_weight=100, weight_unit='kg').clean()
    def test_UT_RC_WT_FT(self): Rack(name='x', site=self.site, u_height=5).clean()
    # State change BR-3: shrink / renumber on existing rack with mounted devices
    def test_UT_RC_SHRINK_below_top_rejected(self):
        rk = self.rack(12); self.dev(rk, 11); rk.u_height = 11
        with self.assertRaises(ValidationError) as e: rk.clean()
        self.assertEqual(fields(e), {'u_height'}); self.assertIn('at least 12', str(e.exception))
    def test_UT_RC_SHRINK_exact_fit_allowed(self):
        rk = self.rack(12); self.dev(rk, 11); rk.u_height = 12; rk.clean()
    def test_UT_RC_SHRINK_no_devices_allowed(self):
        rk = self.rack(12); rk.u_height = 1; rk.clean()
    def test_UT_RC_SHRINK_device_without_position_ignored(self):
        rk = self.rack(12); self.dev(rk, None, None); rk.u_height = 1; rk.clean()
    def test_UT_RC_START_above_lowest_device_rejected(self):
        rk = self.rack(12); self.dev(rk, 1); rk.starting_unit = 2
        with self.assertRaises(ValidationError) as e: rk.clean()
        self.assertEqual(fields(e), {'starting_unit'})
    def test_UT_RC_START_equal_lowest_device_ok(self):
        rk = self.rack(12); self.dev(rk, 3); rk.starting_unit = 3; rk.u_height = 12; rk.clean()
    def _rt(self, h, slug):
        return RackType.objects.create(manufacturer=self.mf, model=slug, slug=slug, form_factor='4-post-cabinet', u_height=h)
    def test_UT_RC_RT_shrink_via_rack_type_reports_rack_type_field(self):
        big, small = self._rt(12, 'big'), self._rt(6, 'small')
        rk = self.rack(12, rack_type=big); self.dev(rk, 11); rk.rack_type = small
        with self.assertRaises(ValidationError) as e: rk.clean()
        self.assertEqual(fields(e), {'rack_type'})
    def test_UT_RC_RT_starting_unit_via_rack_type(self):
        a = self._rt(12, 'a'); b = RackType.objects.create(manufacturer=self.mf, model='b', slug='b', form_factor='4-post-cabinet', u_height=12, starting_unit=5)
        rk = self.rack(12, rack_type=a); self.dev(rk, 1); rk.rack_type = b
        with self.assertRaises(ValidationError) as e: rk.clean()
        self.assertEqual(fields(e), {'rack_type'})
    def test_UT_RC_LOC_existing_rack_with_matching_location_passes_inner_check(self):
        rk = self.rack(12, location=self.loc); rk.clean()

# --------------------------------------------- Device.clean (rack/face/position)
class DeviceClean(Base):
    def test_UT_DC_01_valid_mount_front(self):
        self.newdev(self.rack(), 10, 'front').clean()
    def test_UT_DC_02_unracked_ok(self): self.newdev().clean()
    # site/location/rack combination
    def test_UT_DC_RACKSITE_TT_rack_in_other_site(self):
        rk = self.rack()
        with self.assertRaises(ValidationError) as e: self.newdev(rk, site=self.site2).clean()
        self.assertEqual(fields(e), {'rack'})
    def test_UT_DC_LOCSITE_location_in_other_site(self):
        with self.assertRaises(ValidationError) as e: self.newdev(location=self.loc_s2).clean()
        self.assertEqual(fields(e), {'location'})
    def test_UT_DC_RACKLOC_rack_location_mismatch(self):
        rk = self.rack(location=self.loc)
        with self.assertRaises(ValidationError) as e: self.newdev(rk, location=self.loc_b).clean()
        self.assertEqual(fields(e), {'rack'})
    def test_UT_DC_RACKLOC_rack_location_match_ok(self):
        rk = self.rack(location=self.loc); self.newdev(rk, location=self.loc).clean()
    def test_UT_DC_RACKLOC_rack_without_device_location_ok(self):
        self.newdev(self.rack(location=self.loc)).clean()
    # rack is None decision
    def test_UT_DC_NORACK_face_rejected(self):
        with self.assertRaises(ValidationError) as e: self.newdev(face='front').clean()
        self.assertEqual(fields(e), {'face'})
    def test_UT_DC_NORACK_position_rejected(self):
        with self.assertRaises(ValidationError) as e: self.newdev(pos=5).clean()
        self.assertEqual(fields(e), {'position'})
    # position and position % 0.5   (MC/DC: TT, TF, F-)
    def test_UT_DC_HALF_TT_not_multiple(self):
        with self.assertRaises(ValidationError) as e: self.newdev(self.rack(), D('1.3'), 'front').clean()
        self.assertEqual(fields(e), {'position'}); self.assertIn('increments of 0.5', str(e.exception))
    def test_UT_DC_HALF_TF_multiple_ok(self): self.newdev(self.rack(), D('1.5'), 'front').clean()
    def test_UT_DC_HALF_FT_no_position_ok(self): self.newdev(self.rack()).clean()
    # position and not face       (MC/DC: TT, TF, F-)
    def test_UT_DC_FACE_TT_position_without_face(self):
        with self.assertRaises(ValidationError) as e: self.newdev(self.rack(), 5, None).clean()
        self.assertEqual(fields(e), {'face'})
    def test_UT_DC_FACE_TF_position_with_face(self): self.newdev(self.rack(), 5, 'rear').clean()
    # position and u_height == 0   (MC/DC)
    def test_UT_DC_0U_TT_zero_u_with_position(self):
        with self.assertRaises(ValidationError) as e: self.newdev(self.rack(), 5, 'front', self.t0).clean()
        self.assertEqual(fields(e), {'position'})
    def test_UT_DC_0U_TF_nonzero_u_with_position(self): self.newdev(self.rack(), 5, 'front', self.t1).clean()
    def test_UT_DC_0U_FT_zero_u_without_position_ok(self): self.newdev(self.rack(), None, None, self.t0).clean()
    # child device type
    def test_UT_DC_CHILD_face_rejected(self):
        with self.assertRaises(ValidationError) as e: self.newdev(self.rack(), None, 'front', self.tchild).clean()
        self.assertEqual(fields(e), {'face'})
    def test_UT_DC_CHILD_position_rejected(self):
        with self.assertRaises(ValidationError) as e: self.newdev(self.rack(), 3, None, self.tchild).clean()
        self.assertTrue(fields(e) & {'position', 'face'})
    def test_UT_DC_CHILD_no_face_no_position_ok(self): self.newdev(self.rack(), None, None, self.tchild).clean()
    # space decision: position and position not in available_units   BR-2 (MC/DC: TT, TF, F-)
    def test_UT_DC_FIT_boundary_10_ok(self): self.newdev(self.rack(), 10, 'front').clean()
    def test_UT_DC_FIT_boundary_11_ok(self): self.newdev(self.rack(), 11, 'front').clean()
    def test_UT_DC_FIT_boundary_12_rejected_above_top(self):
        with self.assertRaises(ValidationError) as e: self.newdev(self.rack(), 12, 'front').clean()
        self.assertIn('already occupied or does not have sufficient space', str(e.exception))
    def test_UT_DC_FIT_overlap_rejected(self):
        rk = self.rack(); self.dev(rk, 10)
        with self.assertRaises(ValidationError) as e: self.newdev(rk, 11, 'front').clean()
        self.assertEqual(fields(e), {'position'})
    def test_UT_DC_FIT_adjacent_below_allowed(self):
        rk = self.rack(); self.dev(rk, 10); self.newdev(rk, 8, 'front').clean()
    def test_UT_DC_FIT_move_onto_self_excluded(self):
        rk = self.rack(); d = self.dev(rk, 10); d.position = D(9); d.clean()   # overlaps own old units only
    def test_UT_DC_FIT_rear_blocked_by_full_depth(self):
        rk = self.rack(); self.dev(rk, 10, 'front')
        with self.assertRaises(ValidationError): self.newdev(rk, 10, 'rear').clean()
    def test_UT_DC_FIT_rear_free_when_front_half_depth(self):
        rk = self.rack(); self.dev(rk, 10, 'front', self.t2half); self.newdev(rk, 10, 'rear', self.t2half).clean()
    def test_UT_DC_FIT_rack_without_position_skips_check(self): self.newdev(self.rack(1), None, None).clean()
    def test_UT_DC_NODEVTYPE_missing_device_type_handled(self):
        Device(name='n', role=self.role, site=self.site, rack=self.rack()).clean()

# ---- extra rows to complete the MCC tables (see docs/06_whitebox_mcc_mcdc.md)
class McCompletion(Base):
    def _free(self, rk, face): return D(10) in rk.get_available_units(u_height=2, rack_face=face)
    def test_UT_AU_MCC_TTF_face_none_matches_none_half_depth(self):
        rk = self.rack(); self.dev(rk, 10, None, self.t2half); self.assertFalse(self._free(rk, None))   # A=T B=T C=F (only via unvalidated data)
    def test_UT_AU_MCC_TTT_face_none_matches_none_full_depth(self):
        rk = self.rack(); self.dev(rk, 10, None, self.t2); self.assertFalse(self._free(rk, None))       # A=T B=T C=T
    def test_UT_DC_RACKLOC_FTx_no_rack_with_location_ok(self):
        Device(name='n', device_type=self.t2, role=self.role, site=self.site, location=self.loc).clean()


# ---- tests added after mutation analysis (each kills a surviving mutant; see docs/09_mutation_ci.md)
class SurvivorKillers(Base):
    def test_UT_MUT_01_location_mismatch_direction_independent(self):
        # kills racks:431 NotEq->Gt (mismatch where location site id is LOWER than rack site id)
        with self.assertRaises(ValidationError): Rack(name='x', site=self.site2, location=self.loc, u_height=5).clean()
    def test_UT_MUT_02_location_match_uses_value_not_identity(self):
        # kills racks:431 NotEq->IsNot: ids > 256 are distinct int objects, equal by value
        a = Site.objects.create(pk=int('100001'), name='BigA', slug='biga')
        loc = Location.objects.create(name='LB', slug='lb', site=a)
        loc = Location.objects.get(pk=loc.pk)                  # site_id re-read from the DB
        Rack(name='x', site_id=int('100001'), location=loc, u_height=5).clean()
    def test_UT_MUT_03_default_u_height_is_one(self):
        # kills racks:573 default 1.0 -> 0.0 (a 1U device cannot start at the half-unit above the top)
        self.assertNotIn(D('12.5'), self.rack(12).get_available_units())
    def test_UT_MUT_04_device_at_position_one_blocks_unit_one(self):
        # kills racks:585 position__gte=1 -> 2
        rk = self.rack(); self.dev(rk, 1, 'front', self.t1)
        self.assertNotIn(D(1), rk.get_available_units())
    def test_UT_MUT_05_invalid_position_below_one_is_ignored(self):
        # kills racks:585 position__gte=1 -> 0 (unvalidated row at 0.5 must not consume U1)
        rk = self.rack(); self.dev(rk, D('0.5'), 'front', self.t1)
        self.assertIn(D(1), rk.get_available_units())
    def test_UT_MUT_06_position_must_be_half_unit_multiple_quarter_rejected(self):
        # kills devices:875 % 0.5 -> % 0.25
        with self.assertRaises(ValidationError) as e: self.newdev(self.rack(), D('1.25'), 'front').clean()
        self.assertEqual(fields(e), {'position'})
        self.assertIn('increments of 0.5', str(e.exception))   # weak-assertion fix: the SPECIFIC rule must fire, not the later fit check
    def test_UT_MUT_07_rack_site_compared_by_value_not_identity(self):
        # kills devices:847 NotEq->IsNot
        rk = Rack.objects.get(pk=self.rack().pk); self.newdev(rk, site=self.site).clean()
    def test_UT_MUT_08_location_site_compared_by_value_not_identity(self):
        # kills devices:851 NotEq->IsNot
        loc = Location.objects.get(pk=self.loc.pk); self.newdev(location=loc).clean()
    def test_UT_MUT_09_rack_location_compared_by_value_not_identity(self):
        # kills devices:857 NotEq->IsNot
        rk = Rack.objects.get(pk=self.rack(location=self.loc).pk); loc = Location.objects.get(pk=self.loc.pk)
        self.newdev(rk, location=loc).clean()
