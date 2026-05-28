# LIVE

import re
import os
import yaml
from types import MethodType
from typing import Generator
from shutil import rmtree
from copy import deepcopy
from typing import Optional as Opt
import cw_parser as cw
from cw_parser import CWElement, in_common, registered_mods
from abc import ABC, abstractmethod
from time import sleep
from mod_data import *
import json
from graphlib import TopologicalSorter
import tkinter as tk
from customtkinter import CTkScrollableFrame

persistent_data_file = "rst_ids.json"

debug_dbs = None
# cw.configure('debug_print',True)
# cw.configure('debug_sleep',0.1)

cw.configure('parser_commands',['PARSER','RST'])
cw.configure('replace_local_variables',True)
cw.configure('expand_inlines',True)

output_path = cw.mod_doc_path("repeating_script_templates")
gfx_path = cw.generate_joined_folder( output_path, 'interface' )
output_path_common = cw.generate_joined_folder( output_path, 'common' )
inline_script_folder_H = cw.generate_joined_folder( output_path_common, 'inline_scripts', 'foreach' )
inline_script_folder_L = cw.generate_joined_folder( output_path_common, 'inline_scripts', 'rst', 'foreach' )
static_modifiers_folder = cw.generate_joined_folder( output_path_common, 'static_modifiers' )
scripted_triggers_folder = cw.generate_joined_folder( output_path_common, 'scripted_triggers' )
script_values_folder = cw.generate_joined_folder( output_path_common, 'script_values' )
scripted_variables_folder = cw.generate_joined_folder( output_path_common, 'scripted_variables' )
intel_exp_path = r"D:\Documents\Paradox Interactive\Stellaris\mod\empire_inspector_3"

languages = [
	'braz_por',
	'english',
	'french',
	'german',
	'japanese',
	'korean',
	'polish',
	'russian',
	'simp_chinese',
	'spanish',
]

exported_blocks = {}
loc_outputs = {}

logfile = open('cw_converter_log.txt','w')
logfile.write('')
logfile.close()

mod_sequence = [ mod for mod in cw.get_mod_order() if (mod.key is not None) ]
mod_sequence.reverse()

def support_utf(s:str):
	return s.encode('utf-8').decode('utf-8')

def log(s):
	s = support_utf(s)
	logfile = open('cw_converter_log.txt','a')
	logfile.write(s+'\n')
	logfile.close()

def generate_file(generator,path,encoding='utf-8',**kwargs):
	file = open(path,'w',encoding=encoding)
	file.write('')
	file.close()
	file = open(path,'a',encoding=encoding)
	for unit in generator(**kwargs):
		file.write( support_utf(unit) )
	file.close()
	return None
			
exclude_files = [
	'03_AI_empire_situations.txt',
	'!!_evolved_order_ascension_perks.txt',
	'!!_evolved_placeholder_ascension_perks.txt',
	'!!_evolved_placeholder_buildings.txt',
	'!!_evolved_placeholder_colony_types.txt',
	'!!_evolved_placeholder_deposits.txt',
	'!!00_order_districts.txt',
	'!!_evolved_placeholder_civics.txt',
	'mem_!!_evolved_placeholder_civics.txt',
	'NDO_!!_evolved_placeholder_origins.txt',
	'originsextended_!!evolved_placeholder_origins.txt',
	'pd_!!_evolved_placeholder_origins.txt',
	'!00_a_policies_organized.txt',
	'!!_evolved_placeholder_jobs.txt',
	'!!_evolved_placeholder_pd_traditions.txt',
	'000_i_matrioshka_brain_dummy.txt',
	'000_i_nicoll_dyson_beam_dummy.txt',
	'000_i_nidavellir_forge_dummy.txt',
	'000_i_stellar_systemcraft_dummy.txt',
	'000_o_birch_world_dummy.txt',
	'000_o_quasi_stellar_obliterator_dummy.txt',
	'000_z_giga_compat_dummy_megas.txt',
	'zze_ow_pd_traditions.txt',
]

conditional_script_template = """inline_script = {{
	script = stu/conditional_script
	CASE = {}
	CONTENTS = {}
}}
"""

inline_script_unit_template_H = """inline_script = {{
	script = $unit${parameter_block}
	$additional_parameters$
}}
"""

master_inline_script_unit_template_H = """inline_script = {{
	script = foreach/{}/{}
	unit = $unit$
	additional_parameters = "$additional_parameters$"
}}
"""

inline_script_unit_template_L = """inline_script = {{
	script = stu/conditional_script
	CASE = {condition}
	CONTENTS = "$repeat$"{parameter_block}
}}
"""

master_inline_script_unit_template_L = """inline_script = {{
	script = rst/foreach/{}/{}
	repeat = "$repeat$"
}}
"""

sprite_unit_template = """	spriteType = {{
		name = GFX_{}_icon_rst
		textureFile = "{}"
	}}
"""
gfx_template = """SpriteTypes = {{
{}}}
"""

civic_potential_types = {
	"not = { has_ethic = ethic_gestalt_consciousness } not = { has_authority = auth_corporate }":'regular',
	"not = { has_ethic = ethic_gestalt_consciousness } nor = { has_authority = auth_corporate has_authority = auth_tec_patrocorporate has_authority = auth_tec_ai_corporate }":'regular',
	"nor = { has_authority = auth_bugged_corporate_democratic has_authority = auth_corporate has_authority = auth_bugged_corporate_imperial } not = { has_ethic = ethic_gestalt_consciousness }":'regular',
	"not = { has_ethic = ethic_gestalt_consciousness } nor = { has_authority = auth_bugged_corporate_democratic has_authority = auth_corporate has_authority = auth_bugged_corporate_imperial }":'regular',
	"has_authority = auth_hive_mind":'hive',
	"or = { has_authority = auth_hive_mind has_authority = auth_tec_hive_biological has_authority = auth_tec_hive_cybernetic }":'hive',
	"or = { has_authority = auth_hive_mind has_authority = auth_tec_hive_biological }":'biohive',
	"has_authority = auth_tec_hive_cybernetic":'cybernetic_hive',
	"or = { has_authority = auth_ancient_machine_intelligence has_authority = auth_machine_intelligence }":'machine',
	"has_authority = auth_machine_intelligence":'machine',
	"or = { has_authority = auth_corporate has_civic = civic_galactic_sovereign_megacorp }":'corporate',
	"or = { or = { has_authority = auth_corporate has_authority = auth_tec_patrocorporate has_authority = auth_tec_ai_corporate } has_civic = civic_galactic_sovereign_megacorp }":'corporate',
	"or = { or = { has_authority = auth_bugged_corporate_democratic has_authority = auth_corporate has_authority = auth_bugged_corporate_imperial } has_civic = civic_galactic_sovereign_megacorp }":'corporate',
	"or = { has_authority = auth_bugged_corporate_democratic has_authority = auth_corporate has_authority = auth_bugged_corporate_imperial }":'corporate',
}

defined_triggers = {
'export_modifier':{
"":'no',
},
'export_value':{
"":'no',
},
'export_trigger':{
"":'always',
"always = no":'never',

"""exists = $country|root$
always = yes""":'exists_country',
"""exists = $country|root$
""":'exists_country',
"""exists = $country|root$
nor = {  }""":'exists_country',
"""exists = $country|root$
not = {  }""":'exists_country',
"""exists = $planet$
""":'exists_planet',
"""exists = $species$
exists = $planet$
""":'exists_species_exists_planet',
"""exists = $country|root$
exists = $species$
""":'exists_country_exists_species',
"""exists = $faction$
""":'exists_faction',
"""[[consider_ai]  ]
exists = $country|root$
exists = $starbase$
""":'consider_ai_exists_country_exists_starbase',
"""[[consider_ai]  ]
exists = $country|root$
exists = $starbase$
exists = owner""":'consider_ai_exists_country_exists_starbase_exists_owner',
"""exists = $country|root$
exists = $leader$
""":'exists_country_exists_leader',
"""[[consider_ai]  ]
exists = $planet$
""":'consider_ai_exists_planet',

"""exists = $country|root$
always = no""":'exists_country_never',
"""exists = $species$
exists = $planet$
always = no""":'exists_species_exists_planet_never',
"""exists = $country|root$
exists = $species$
always = no""":'exists_country_exits_species_never',

"""exists = $country|root$
has_overlord_dlc = yes""":'exists_country_has_overlord_dlc',
"""[[consider_ai]  ]
exists = $planet$
has_overlord_dlc = yes""":'exists_planet_has_overlord_dlc',
"""exists = $country|root$
host_has_dlc = Federations""":'exists_country_has_federation_dlc',
"""exists = $country|root$
has_paragon_dlc""":'exists_country_has_paragon_dlc',

"""exists = $country|root$
not = { is_machine_empire = yes }""":'exists_country_not_machine',
"""exists = $country|root$
is_machine_empire = yes""":'exists_country_is_machine',
"""exists = $country|root$
is_hive_empire = yes""":'exists_country_is_hive',
"""exists = $country|root$
is_gestalt = yes""":'exists_country_is_gestalt',
"""exists = $country|root$
is_gestalt = no""":'exists_country_not_gestalt',
"""exists = $country|root$
or = {
	is_machine_empire = yes
	is_hive_empire = yes
}""":'exists_country_is_gestalt',

"""exists = $country|root$
not = { exists_country_is_gestalt = { country = $country|root$ } }""":'exists_country_not_gestalt',
"""exists = $country|root$
not = { exists_country_is_machine = { country = $country|root$ } exists_country_is_hive = { country = $country|root$ } }""":'exists_country_not_gestalt',
"""exists = $country|root$
not = { exists_country_is_hive = { country = $country|root$ } exists_country_is_machine = { country = $country|root$ } }""":'exists_country_not_gestalt',
"""exists = $country|root$
not = { exists_country_is_machine = { country = $country|root$ } }""":'exists_country_not_machine',


"""[[consider_ai]  ]
exists = $planet$
has_upgraded_capital = yes""":'exists_planet_has_upgraded_capital',
"""[[consider_ai]  ]
exists = $planet$
has_major_upgraded_capital = yes""":'exists_planet_has_major_upgraded_capital',

"""[[consider_ai]  ]
exists = $planet$
has_branch_office = yes
branch_office_owner = { is_criminal_syndicate = no }""":'consider_ai_exists_planet_has_non_criminal_branch_owner',
"""[[consider_ai]  ]
exists = $planet$
has_branch_office = yes
branch_office_owner = {
	$consider_ai|never$ = no
	is_criminal_syndicate = no
}""":'consider_ai_exists_planet_has_non_criminal_player_branch_owner',
"""[[consider_ai]  ]
exists = $planet$
has_branch_office = yes
branch_office_owner = { is_criminal_syndicate = yes }""":'consider_ai_exists_planet_has_criminal_branch_owner',
"""[[consider_ai]  ]
exists = $planet$
has_branch_office = yes
branch_office_owner = {
	$consider_ai|never$ = no
	is_criminal_syndicate = yes
}""":'consider_ai_exists_planet_has_criminal_player_branch_owner',


"""exists = $planet$
exists = owner
nor = {
	uses_district_set = city_world
	uses_district_set = ring_world
	uses_district_set = habitat
}
is_special_colony_type = no
is_capital = no""":'rst_standard_colony_type_trigger',
"""exists = $planet$
exists = owner
nor = {
	uses_district_set = city_world
	uses_district_set = ring_world
	uses_district_set = habitat
}
is_capital = no
is_special_colony_type = no""":'rst_standard_colony_type_trigger',
"""exists = $planet$
is_capital = yes
nand = {
	exists = owner
	owner = {
		or = {
			is_playable = no
			is_gestalt = yes
		}
	}
}""":'rst_capital_colony_type_trigger',
"""exists = $planet$
uses_district_set = habitat
is_capital = no""":'rst_habitat_colony_type_trigger',
"""exists = $planet$
uses_district_set = ring_world
is_capital = no""":'rst_ring_colony_type_trigger',
"""exists = $planet$
uses_district_set = city_world
is_capital = no""":'rst_ecu_colony_type_trigger',

"""exists = $country|root$
has_technology = tech_ascension_theory""":'rst_standard_ambition_trigger',

"host_has_dlc = Utopia":'has_utopia',
"host_has_dlc = \"Synthetic Dawn Story Pack\"":'has_synthethic_dawn',
"host_has_dlc = Megacorp":'has_megacorp_dlc', # not in vanilla
"host_has_dlc = Apocalypse":'has_apocalypse', # not in vanilla
"host_has_dlc = \"Necroids Species Pack\"":'has_necroids',
"host_has_dlc = Federations":'has_federations_dlc',
"host_has_dlc = \"Plantoids Species Pack\"":'has_plantoids',
"host_has_dlc = \"Humanoids Species Pack\"":'has_humanoids',
"host_has_dlc = \"Lithoids Species Pack\"":'has_lithoids',
"host_has_dlc = \"galactic paragons\"":'has_paragon_dlc',

"""exists = $target$
exists = $observer$
has_policy_flag = enlightenment_allowed
custom_tooltip = {
	fail_text = cannot_enlighten_fanatic_xenophobe
	$target$ = {
		exists = owner
		owner = {
			not = { has_ethic = ethic_fanatic_xenophobe }
		}
	}
}
nor = {
	has_valid_civic = civic_fanatic_purifiers
	has_valid_civic = civic_hive_devouring_swarm
	has_valid_civic = civic_machine_terminator
}""":'rst_enlightenment_allowed_trigger',

"""[[consider_ai]  ]
exists = $country|root$
exists = $starbase$
is_orbital_ring = yes""":'consider_ai_exists_country_exists_starbase_is_orbital_ring',
"""[[consider_ai]  ]
exists = $country|root$
exists = $starbase$
is_orbital_ring = no""":'consider_ai_exists_country_exists_starbase_not_orbital_ring',

"""exists = $country|root$
exists = $species$
exists = $country|root$
$country|root$ = {
	or = {
		is_machine_empire = yes
		has_technology = tech_droid_workers
	}
	not = { has_policy_flag = ai_outlawed }
}""":'rst_droid_trait_trigger',
"""exists = $country|root$
exists = $species$
exists = $country|root$
$country|root$ = {
	or = {
		is_machine_empire = yes
		has_technology = tech_synthetic_leaders
	}
	not = { has_policy_flag = ai_outlawed }
}""":'rst_synthetic_leader_species_trait_trigger',
"""exists = $country|root$
exists = $species$
exists = $country|root$
$country|root$ = { has_technology = tech_lithoid_transgenesis }""":'rst_lithoid_transgenic_trait_trigger',
"""exists = $country|root$
exists = $species$
exists = $country|root$
$country|root$ = { has_technology = tech_plantoid_transgenesis }""":'rst_plantoid_transgenic_trait_trigger',
"""exists = $country|root$
exists = $species$
exists = $country|root$
$country|root$ = { is_overtuned_empire = yes }""":'rst_overtuned_trait_trigger',

"""exists = $country|root$
exists = $leader$
not = {
	$country|root$ = { is_machine_empire = yes }
}""":'exists_country_exists_leader_not_machine',
"""exists = $country|root$
exists = $leader$
not = {
	$country|root$ = { is_gestalt = yes }
}""":'exists_country_exists_leader_not_gestalt',
"""exists = $country|root$
exists = $leader$
$country|root$ = { is_machine_empire = yes }""":'exists_country_exists_leader_machine',
"""exists = $country|root$
exists = $leader$
not = { leader_class = ruler }
not = {
	$country|root$ = { is_gestalt = yes }
}""":'rst_standard_ruler_trait_trigger',

"""exists = $country|root$
has_tradition = tr_psionics_adopt""":'psionic_agenda_potential_trigger',

"""leader_class = admiral""":'leader_is_admiral',
"""leader_class = general""":'leader_is_general',
"""leader_class = scientist""":'leader_is_scientist',
"""leader_class = governor""":'leader_is_governor',
"""or = {
	leader_class = general
	leader_class = admiral
}""":'leader_is_military',
"""or = {
	leader_class = admiral
	leader_class = general
}""":'leader_is_military',
"""or = {
	leader_class = admiral
	leader_class = general
	leader_class = scientist
	leader_class = governor
}""":'leader_is_nonenvoy',
"""or = {
	leader_class = scientist
	leader_class = admiral
	leader_class = general
	leader_class = governor
}""":'leader_is_nonenvoy',
"""or = {
	leader_class = general
	leader_class = governor
}""":'leader_is_general_or_governor',

"""exists = $country|root$
exists = $leader$
has_paragon_dlc = no""":'paragon_replaced_trait_trigger',
"""exists = $country|root$
exists = $leader$
has_paragon_dlc = yes""":'paragon_dlc_trait_trigger',
"""exists = $country|root$
exists = $leader$
is_ruler = no""":'nonruler_trait_trigger',
"""exists = $country|root$
exists = $leader$
has_paragon_dlc = yes
has_trait = subclass_admiral_aggressor""":'aggressor_subspec_trigger',
"""exists = $country|root$
exists = $leader$
has_paragon_dlc = yes
has_trait = subclass_admiral_tactician""":'tactician_subspec_trigger',
"""exists = $country|root$
exists = $leader$
has_paragon_dlc = yes
has_trait = subclass_admiral_strategist""":'strategist_subspec_trigger',
"""exists = $country|root$
exists = $leader$
has_paragon_dlc = yes
has_trait = subclass_general_invader""":'invader_subspec_trigger',
"""exists = $country|root$
exists = $leader$
has_paragon_dlc = yes
has_trait = subclass_general_marshall""":'marshall_subspec_trigger',
"""exists = $country|root$
exists = $leader$
has_paragon_dlc = yes
has_trait = subclass_general_protector""":'protector_subspec_trigger',
"""exists = $country|root$
exists = $leader$
has_paragon_dlc = yes
has_trait = subclass_governor_pioneer""":'pioneer_subspec_trigger',
"""exists = $country|root$
exists = $leader$
has_paragon_dlc = yes
has_trait = subclass_governor_economist""":'economist_subspec_trigger',
"""exists = $country|root$
exists = $leader$
has_paragon_dlc = yes
has_trait = subclass_governor_visionary""":'visionary_subspec_trigger',
"""exists = $country|root$
exists = $leader$
has_paragon_dlc = yes
has_trait = subclass_scientist_analyst""":'analyst_subspec_trigger',
"""exists = $country|root$
exists = $leader$
has_paragon_dlc = yes
has_trait = subclass_scientist_researcher""":'researcher_subspec_trigger',
"""exists = $country|root$
exists = $leader$
has_paragon_dlc = yes
has_trait = subclass_scientist_explorer""":'explorer_subspec_trigger',


}
}

def conditional_script( text, condition ):
	if condition in ( '@1', '@[ 1 ]' ):
		return text+'\n'
	else:
		text = cw.indent( text, 2, initial_linebreak=True )
		text = f"{text}\n\t"
		text = cw.quote(cw.escapeString(text))
		return conditional_script_template.format( condition, text )

def in_block_check( element:CWElement, block_names:list[str] ):
	for parent in element.parent_hierarchy():
		for name in block_names:
			if cw.match(parent.name,name):
				return True
	return False

def trim_dbes( l:list['DBElement'] ) -> list['DBElement']:
	return [ e for e in l if e.active ]

with open(persistent_data_file,'r') as file:
	element_indices = json.load(file)
ei = len(element_indices)

class OrderingBlock():
	def __init__(self):
		self.positioning_originals:dict[tuple[str,str],'DBElement'] = {}
		self.prev_dbe = None
		self.order = None

	def add(self,dbe:'DBElement'):
		prev_dbe = self.prev_dbe
		if prev_dbe and ( dbe.mod == prev_dbe.mod ):
			dbe.add_prev_dbe(prev_dbe)
		if dbe.is_positioning_original:
			self.positioning_originals[dbe.positioning_key()] = dbe
		self.prev_dbe = dbe

	def id_order(self) -> Generator[tuple[str,str],None,None]:
		if self.order is None:
			graph = {}
			for key in self.positioning_originals:
				graph[key] = { dbe.positioning_key() for dbe in self.positioning_originals[key].prev_dbes }
			ts = TopologicalSorter( graph )
			self.order = list(ts.static_order())
		yield from self.order
	
	def ordered_dbes(self) -> Generator['DBElement',None,None]:
		for key in self.id_order():
			original = self.positioning_originals[key]
			yield from trim_dbes(original.modded_versions)

class LoopBreakingInterface(tk.Tk):
	def __init__(self, loop:list[CWElement]):
		super().__init__()
		self.loop = loop
		self.origin = loop[-1]
		self.create_widgets()

	def create_widgets(interface):
		loop_display = CTkScrollableFrame(interface,width=600,height=600)
		loop_display.grid(sticky="nsew")

		class itemLabel(tk.Label):
			def __init__(self,item:DBElement):
				if item.mod.key == 'base':
					color = 'steel blue'
				elif item.mod.key == interface.origin.mod.key:
					color = 'red'
				else:
					color = 'deep pink'
				text = f"{item.mod.key}: {item.id}"
				super().__init__(loop_display,text=text,background=color)

		class LoopInterfaceItem():
			def break_link(self):
				self.second_item.prev_dbes.remove(self.first_item)
				interface.destroy()
			
			def __init__(self,first_item:'DBElement',second_item:'DBElement'):
				self.first_item = first_item
				self.second_item = second_item
				b = tk.Button( loop_display, text="<>", command=self.break_link )
				b.grid()
				itemLabel(second_item).grid()
		
		itemLabel(interface.origin).grid()
		for i in range( len(interface.loop) ):
			LoopInterfaceItem( interface.loop[i-1], interface.loop[i] )




class SequenceManager(ABC):

	def __init__(self):
		super().__init__()
		self.blocks = {}

	@abstractmethod
	def done(self) -> bool:
		pass

	@abstractmethod
	def block_key(self,dbe:'DBElement'):
		pass

	@abstractmethod
	def block_order(self):
		pass

	def ordered_blocks(self) -> Generator[OrderingBlock,None,None]:
		for key in self.block_order():
			yield self.blocks[key]

	def id_order(self) -> Generator[tuple[str,str],None,None]:
		for block in self.ordered_blocks():
			yield from block.id_order()

	def ordered_dbes(self) -> Generator['DBElement',None,None]:
		for block in self.ordered_blocks():
			yield from block.ordered_dbes()

	def add(self,dbe:'DBElement'):
		key = self.block_key(dbe)
		block = self.blocks.setdefault( key, OrderingBlock() )
		block.add(dbe)

class FNSequenceManager(SequenceManager):
	def __init__(self):
		super().__init__()
		self.file_order = None

	def done(self) -> bool:
		return self.file_order is not None
	
	def block_key(self,dbe:'DBElement') -> str:
		return dbe.positioning_original.filename

	def block_order(self):
		if not self.done():
			file_order = list(self.blocks) # intentionally uses the keys not the values
			file_order.sort()
			self.file_order = file_order
		yield from self.file_order
		

class NestedSequenceManager(SequenceManager):
	def __init__(self,parent_db:'CWDatabase'):
		super().__init__()
		self.parent_sequence = parent_db.sequence_manager

	def done(self) -> bool:
		return self.parent_sequence.done()
	
	def block_key(self, dbe:'DBElement') -> tuple[str,str]:
		parent = dbe.parent
		id = parent.id
		mod = parent.positioning_original.mod.key
		return dbe.parent.positioning_key()

	def block_order(self):
		for id in self.parent_sequence.id_order():
			if id in self.blocks:
				yield id

def template_substitution(templates,key,value):
	for template in templates:
		yield [ t.replace( f'<{key}>', value )  for t in template ]

class DBElement():
	def __init__( self, db:'CWDatabase', mod:Mod, filename:str, parent=None, numeric_id=None ) -> None:
		self.db = db
		self.parameters = {}
		self.id = None
		self.output_batch = None
		self.mod = mod
		self.filename = filename
		self.parent = parent
		self.active = True
		self.numeric_id = numeric_id
		self.identical_dbes = []
		self.overwrites = []
		self.is_original = True
		self.original = self
		self.is_positioning_original = True
		self.use_for_positioning = True
		self.positioning_original = self
		self.modded_versions = [self]
		self.prev_dbes = []
		self.placed = False
		for mod_key in db.filenames:
			if ( mod_key != mod.key ) and ( filename in db.filenames[mod_key] ):
				other_mod = registered_mods[mod_key]
				if other_mod.inherits_from(mod):
					self.overwrites.append( other_mod )
				elif not mod.inherits_from(other_mod):
					if mod.priority() < other_mod.priority():
						self.overwrites.append( other_mod )
					log( f"overwrite conflict between {mod.key} and {other_mod.key}: {filename}" )
			
	def __repr__(self) -> str:
		return f'{self.id}({self.mod})'
	
	def parent_id(self) -> str|None:
		if self.parent is None:
			return None
		else:
			return self.parent.id
		
	def positioning_key(self) -> tuple[str,str]:
		original = self.positioning_original
		return (original.id,original.mod.key)

	def addOverwrite( self, mod:Mod, full_file:bool=False ):
		if not ((mod in self.overwrites) or (mod in self.mod.has_compat_patches)):
			self.overwrites.append(mod)

	def __eq__( self, other ) -> bool:
		for param in self.parameters:
			if self.parameters[param] != other.parameters[param]:
				return False
		return True

	def assessOverwriting( self, other ):
		# self is new element, other existing one; self will be later in priority order
		if ( self.id == other.id ):
			if ( self.mod.inherits_from(other.mod) ):
				if other.is_original:
					if self.is_original:
						self.is_original = False
						self.original = other
					else:
						log(f"{self.db.singular} {self.id} in {self.mod.key} inherits from multiple originals ({other.mod.key}, {self.original.mod.key})")
				if (self.parent_id() == other.parent_id()) and other.is_positioning_original:
					if self.is_positioning_original:
						self.is_positioning_original = False
						if self.mod == other.mod:
							self.use_for_positioning = False
						self.positioning_original = other
						other.modded_versions.append(self)
					else:
						log(f"{self.db.singular} {self.id} in {self.mod.key} inherits from multiple positioning originals ({other.mod.key}, {self.positioning_original.mod.key})")
				if self==other:
					other.identical_dbes.append(self)
			if ( not self.filename in db.filenames[other.mod.key] ) and ( not other.filename in db.filenames[self.mod.key] ):
				if self.db.overwrite_type == 'merge':
					other.addOverwrite(self.mod)
				elif self.db.overwrite_type == 'LIOS':
					if self.filename > other.filename:
						other.addOverwrite(self.mod)
					else:
						self.addOverwrite(other.mod)

	def overwrites_match( self, other ) -> bool:
		for mod in mod_sequence:
			if mod in ( self.mod, other.mod ):
				continue
			if ( mod in self.overwrites ) != ( mod in other.overwrites ):
				return False
			return True

	def mergeDuplicates( self ):
		self.identical_dbes = trim_dbes(self.identical_dbes)
		if self.db.overwrite_type == 'merge':
			self.identical_dbes.sort( key = lambda x:(x.mod.priority()) )
		else:
			self.identical_dbes.sort( key = lambda x:(x.filename,x.mod.priority()) )
		for other in self.identical_dbes:
			if self.overwrites_match( other ):
				if other.mod in self.overwrites:
					self.overwrites.remove(other.mod)
				else:
					print( f"overwrite merging error on {db.singular} {self.id} mods {self.mod.key}, {other.mod.key}" )
					log( f"overwrite merging error on {db.singular} {self.id} mods {self.mod.key}, {other.mod.key}" )
				other.active = False

	def loc_substitution(self,templates):
		for param in self.parameters:
			templates = template_substitution(templates,param,self.parameters[param])
		templates = template_substitution(templates,'mod',self.mod.key)
		templates = template_substitution(templates,'mod_check',self.mod.key)
		yield from templates

	def fillTemplate( self, template ) -> str:
		for param in self.parameters:
			template = template.replace( f'<{param}>', self.parameters[param] )
		template = template.replace( '<mod>', self.mod.key )
		return template
		
	def iconUnit( self ) -> str:
		return sprite_unit_template.format( self.id, self.fillTemplate(self.db.icon_template) )

	def inlineScriptUnit( self, heavy=False ) -> str:
		mod_check_block = self.mod.loaded_indicator(True)
		for mod in self.overwrites:
			mod_check_block += f" * {mod.loaded_indicator(False)}"
		parameter_block = ""
		for param in self.parameters:
			parameter_block += f"\n\t{param} = {self.parameters[param]}"
		if self.numeric_id is not None:
			parameter_block += f"\n\tnumeric_id = {self.numeric_id}"
		if self.mod is not None:
			if self.mod.is_base:
				mod_key = 'vanilla'
			else:
				mod_key = self.mod.key
			original_mod = self.original.mod
			if self.mod.is_base:
				source_mod_key = 'vanilla'
			else:
				source_mod_key = self.mod.key
			parameter_block += f"\n\tsource_mod = {source_mod_key}"
		if heavy:
			script = inline_script_unit_template_H.format(parameter_block=parameter_block)
			return conditional_script( script, f"@[ {mod_check_block} ]" )
		else:
			return inline_script_unit_template_L.format(condition=f"@[ {mod_check_block} ]",parameter_block=parameter_block)

	def get_loop(self,origin=None,sequence:list['DBElement']=[],test:set|None=None) -> list['DBElement']|None:
		if origin is None:
			origin = self.positioning_original
		if test is None:
			test = set()
		if self.positioning_key() in test: # previously found nothing
			return None
		sequence = sequence.copy()
		sequence.append(self)
		for prev_dbe in self.prev_dbes:
			if prev_dbe is origin:
				sequence.reverse()
				return sequence
			loop = prev_dbe.get_loop(origin,sequence,test)
			if loop:
				return loop
		test.add(self.positioning_key())

	def position_after(self,target:'DBElement',test:set=None) -> bool:
		if test is None:
			test = set()
		if self.positioning_key() in test: # previously failed same test
			return False
		for prev_dbe in self.prev_dbes:
			if (prev_dbe is target) or prev_dbe.position_after(target,test):
				return True
		test.add(self.positioning_key())
		return False

	def add_prev_dbe(self,prev_dbe:'DBElement'):
		prev_orig = prev_dbe.positioning_original
		own_orig = self.positioning_original
		debug = ( "trade_policy_trade_policy_science_1" in (prev_dbe.id,self.id) )
		if (self.is_positioning_original or prev_dbe.is_positioning_original):
			own_orig.prev_dbes.append(prev_orig)
		if self.db.can_write:
			while True:
				loop = own_orig.get_loop()
				if loop:
					LoopBreakingInterface(loop).mainloop()
				else:
					break

class exportedBlock():
	def __init__( self, key, text, mod:Mod, filename, allow_conditional=True ) -> None:
		self.key = key
		self.text = text
		self.mod = mod
		self.filename = filename
		self.allow_conditional = allow_conditional
	
	def textOutput( self ):
		output_text = f"{self.key} = {{ { cw.indent( self.text, initial_linebreak=True ) }\n }}"
		if self.allow_conditional:
			return conditional_script( output_text, f"@[ {self.mod.loaded_indicator(True)} ]" )
		else:
			return output_text+'\n'

class exportDestination():
	def __init__( self, path ) -> None:
		self.path = path
		self.blocks = []
	
	def add(self,block):
		self.blocks.append(block)

	def textOutput(self):
		for block in self.blocks:
			yield block.textOutput()

	def getKeyForText( self, text:str, mod:Mod ):
		for block in self.blocks:
			if ( block.text == text ) and ( mod.inherits_from(block.mod) ):
				return block.key
		return None

	def write(self):
		self.blocks.sort( key = lambda x:(x.filename,x.mod.priority()) )
		generate_file( self.textOutput, self.path )

class entryGenerator(ABC):
	def __init__(
		self,
		key,
		singular=None,
		inline_script_path=None,
		loc_templates = None,
		additional_templates=None,
		can_write=True,
		top_level=True,
		debug=False,
		icon_template=None,
		output_batch_key = None,
	):
		loc_templates = loc_templates or []
		additional_templates = additional_templates or []
		print(f'defining entry generator {key}')
		self.key = key
		if singular is None:
			self.singular = key[:-1]
		else:
			self.singular = singular
		if inline_script_path is None:
			self.inline_script_path = [self.singular]
		else:
			self.inline_script_path = inline_script_path
		self.loc_templates = loc_templates
		self.additional_templates = additional_templates
		self.can_write = can_write
		self.top_level = top_level
		self.icon_template = icon_template
		self.debug = debug
		self.output_batch_key = output_batch_key
		self.output_batches = []
		self.has_folder = False
		self.overwrite_type = None

	def setup(self):
		pass

	def readFiles(self):
		pass

	def getContents(self,mod:Mod):
		pass

	def processCW(self):
		pass

	def mergeDuplicates(self):
		pass

	@abstractmethod
	def inlineScriptUnits( self, heavy, output_batch=None ):
		pass

	@abstractmethod
	def masterInlineScriptUnits( self, heavy ):
		pass

	@abstractmethod
	def iconUnits( self ):
		pass

	@abstractmethod
	def loc_substitution( self, templates ):
		pass

	@abstractmethod
	def fillTemplate( self, template ):
		pass

	def write(self,heavy):

		if heavy:
			inline_script_folder = inline_script_folder_H
		else:
			inline_script_folder = inline_script_folder_L
		inline_script_path = cw.generate_joined_folder( inline_script_folder, *self.inline_script_path[:-1] )
		path = os.path.join( inline_script_path, self.inline_script_path[-1]+'.txt' )
		print( f"writing file {path}" )
		if self.output_batch_key is None:
			generate_file( self.inlineScriptUnits, path, heavy=heavy )
		else:
			generate_file( self.masterInlineScriptUnits, path, heavy=heavy )
			inline_script_path = cw.generate_joined_folder( inline_script_folder, self.inline_script_path[-1] )
			for batch in self.output_batches:
				path = os.path.join( inline_script_path, batch+'.txt' )
				generate_file( self.inlineScriptUnits, path, output_batch=batch, heavy=heavy )

		if self.icon_template is not None:
			print( f"writing icons for database {self.key}" )
			gfx_units = []
			for icon in self.iconUnits():
				gfx_units.append( icon )
			gfx = gfx_template.format( ''.join(gfx_units) )
			icon_filename = f"{self.singular}_icons_rst.gfx"
			gfx_file_path = os.path.join( gfx_path, icon_filename )
			gfx_file = open(gfx_file_path,'w',encoding='utf-8')
			gfx_file.write( support_utf( gfx ) )
			gfx_file.close()

		if self.loc_templates:
			loc_output = {}
			for key, value in self.loc_substitution(self.loc_templates):
				loc_output[key] = value.replace('\n','\\n')
			loc_output.update(self.loc_substitution(self.loc_templates))
			for lan in languages:
				output_path = os.path.join(intel_exp_path,'localisation',lan,f"ie_autogenerated_loc_{self.key}.yml")
				with open(output_path,'w') as output_file:
					yaml.dump(
						{f"l_{lan}":loc_output},
						output_file,
						default_flow_style=False,
						encoding='utf-8-sig',
						allow_unicode=True,
						width=float("inf"),
					)

		for template_key, encoding in self.additional_templates:
			template = templates[template_key]
			path = os.path.join( 'Autogenerated', template_key )+'.txt'
			print( f"writing file {path}" )
			generate_file( self.fillTemplate, path, encoding=encoding, template=template )

class CWDatabase(entryGenerator):
	def __init__(
		self,
		key,
		script_params,
		primary_key,
		read_files=None,
		get_contents=None,
		get_subelements=None,
		filter=lambda x:True,
		has_folder=True,
		input_folder=None,
		file_suffix = '.txt',
		singular=None,
		inline_script_path=None,
		loc_templates=[],
		additional_templates=[],
		subunits=[],
		can_write=True,
		top_level=True,
		array_key=None,
		subelement_name=None,
		subelement_block=None,
		debug=False,
		reverse=False,
		icon_template=None,
		overwrite_type='LIOS',
		non_expanded_blocks = [],
		output_batch_key = None,
		order_by = None,
		min_version = cw.Version('1.0'),
		max_version = cw.Version('20.0'),
		subelement_index_keys=None,
	):
		super().__init__(
			key,
			singular=singular,
			inline_script_path=inline_script_path,
			loc_templates=loc_templates,
			additional_templates=additional_templates,
			can_write=can_write,
			top_level=top_level,
			debug=debug,
			icon_template=icon_template,
			output_batch_key=output_batch_key,
		)
		self.script_params = script_params
		self.primary_key_name = primary_key
		self.subelement_index_keys = subelement_index_keys
		self.primary_key = script_params[primary_key]['val']
		self.filter = filter
		self.has_folder = has_folder
		if has_folder:
			self.input_folder = input_folder or in_common(key)
			if read_files is not None:
				self.readFiles = MethodType(read_files,self)
		else:
			self.readFiles = MethodType( lambda x:None, self )
		self.file_suffix = file_suffix
		self.parent_db = None
		self.sequence_manager = FNSequenceManager()
		self.subunits = subunits
		self.cw_data = {}
		self.db_elements = []
		self.filenames = {}
		if get_contents is not None:
			self.getContents = MethodType(get_contents,self)
		if get_subelements is not None:
			self.getSubelements = MethodType(get_subelements,self)
		elif array_key is not None:
			self.getSubelements = self.forArrayLookup
		elif subelement_name is not None:
			self.getSubelements = self.getSubelementsByName
		elif subelement_block is not None:
			self.getSubelements = self.getSubelementsFromBlock
		self.array_key = array_key
		self.subelement_name = subelement_name
		self.subelement_block = subelement_block
		self.reverse = reverse
		self.overwrite_type = overwrite_type
		self.non_expanded_blocks = non_expanded_blocks
		self.order_by = order_by
		self.min_version = min_version
		self.max_version = max_version
		self.sequence_graph = {}

	def setup(self):
		self.subunits = [ databases[s] for s in self.subunits ]
		for subunit_db in self.subunits:
			subunit_db.sequence_manager = NestedSequenceManager(self)

	def getCWData(self,mod_key):
		if mod_key in self.cw_data:
			data = self.cw_data[mod_key]
			for element in data.contents():
				if not 'written_flag' in element.metadata:
					element.metadata['written_flag'] = False
				if not 'mod' in element.metadata:
					element.metadata['mod'] = mod_key
			return data
		else:
			return cw.CWList()


	def readFiles(self):
		for mod in mod_sequence:
			mod_key = mod.key
			cw.configure('context_mod',mod)
			self.filenames[mod_key] = []
			for file in mod.getFiles( self.input_folder, exclude_files=exclude_files, file_suffix=self.file_suffix ):
				self.filenames[mod_key].append( file.name )
			print( f"reading files for mod ({mod.priority()}/{len(mod_sequence)}) {mod_key} database {self.key}" )
			CW_list = mod.read_folder( self.input_folder, exclude_files=exclude_files, replace_local_variables=True, file_suffix=self.file_suffix, overwrite_type=self.overwrite_type )
			self.cw_data[mod.key] = CW_list
			for element in self.getCWData(mod.key).contents():
				if self.overwrite_type == 'merge':
					for parent_mod in mod.inheritance():
						for pm_element in self.getCWData(parent_mod.key).contents():
							if (pm_element.name==element.name) and (pm_element.filename!=element.filename) and pm_element.hasSubelements() and element.hasSubelements():
								for subelement in pm_element.value:
									if not 'merged' in subelement.metadata: # don't copy copied stuff
										subelement_copy = deepcopy(subelement)
										subelement_copy.metadata['merged']=True
										element.value.append(subelement_copy)
					# if self.debug:
					# 	log('> '+str(element))
				# if self.reverse:
				# 	CW_list.reverse()
				self.cw_data[mod.key] = CW_list

	def getContents(self,mod:Mod):
		for element in self.getCWData(mod.key).contents():
			if element.hasSubelements():
				yield element

	def lookup(self,key,mod:Mod,attribute=None,default=None):
		key = cw.resolveValue(key)
		if attribute is None:
			attribute = self.primary_key
		else:
			attribute = self.script_params[attribute]['val']
		for parent_mod in mod.inheritance():
			for element in self.getContents(parent_mod):
				compare = cw.resolveValue( attribute(element,mod,self), mod )
				if key == compare:
					return element
		if default is not None:
			return CWElement(default)

	def parameterValues(self,element:CWElement,mod:Mod,prefix='',params=None):
		if params is None:
			params = self.script_params

		for param in params:
			param_data = self.script_params[param]
			value = cw.valueString( param_data['val'](element,mod,self) )
			yield (prefix+param,value)

			if 'index' in param_data:
				id_key = f"@rst_{param_data['index']}_id_{value}"
				if not id_key in element_indices:
					global ei
					ei += 1
					element_indices[id_key] = str(ei)
				yield (f"{prefix}{param}_id",str(element_indices[id_key]))

			if 'foreign_key' in param_data:
				foreign_db = databases[ param_data['foreign_key'][0] ]
				lookup_prefix = param_data['foreign_key'][1]
				lookup_params = param_data['foreign_key'][2]
				linked_element = foreign_db.lookup( value, mod )
				if linked_element is None:
					if value != 'no':
						print( f"could not find {foreign_db.singular} {value} for {self.singular}" )
						log( f"could not find {foreign_db.singular} {value} for {self.singular}" )
					for param in lookup_params:
						yield (lookup_prefix+param,'no')
				else:
					yield from foreign_db.parameterValues( linked_element, mod, prefix=lookup_prefix, params=lookup_params )

	def positional_id(self,template,element,mod):
		sik = tuple(
			[
				self.script_params[k]['val'](element,mod,self)
				for k
				in self.subelement_index_keys
			]
		)
		if not 'position_index' in element.metadata:
			parent_element = element.parent()
			if parent_element is None:
				element.metadata['position_index'] = 0
			else:
				si_dict = parent_element.metadata.setdefault( 'subelement_indices', {} )
				si_dict.setdefault(sik,0)
				si_dict[sik] += 1
				element.metadata['position_index'] = si_dict[sik]
		si = element.metadata['position_index']
		return template.format( *sik, si )

	def processCWElement(
		self,
		element:CWElement,
		mod:Mod,
		parent=None,
	):
		if self.filter( element ) and ( element.mod == mod ):
			element_parent = element.parent()
			dbe = DBElement( db=self, mod=mod, filename=element.filename, parent=parent )
			for param, value in self.parameterValues(element,mod):
				dbe.parameters[param] = value
			dbe.id = dbe.parameters[self.primary_key_name]
			# if db.debug:
			# 	print( f" > {dbe.id}" )
			if self.output_batch_key is not None:
				output_batch = dbe.parameters[self.output_batch_key]
				dbe.output_batch = output_batch
				if not output_batch in self.output_batches:
					self.output_batches.append(output_batch)
			for dbe2 in self.db_elements:
				dbe.assessOverwriting(dbe2)
			if dbe.use_for_positioning:
				self.sequence_manager.add(dbe)
			for subunit in self.subunits:
				for subelement in subunit.getSubelements(mod,element):
					subunit.processCWElement(subelement,mod,parent=dbe)
			if 'element_invalid' in element.metadata:
				dbe.active = False
			else:
				self.db_elements.append(dbe)

	def processCW(self):
		for mod in mod_sequence:
			mod_key = mod.key
			cw.configure('context_mod',mod)
			print( f"processing mod ({mod.priority()}/{len(mod_sequence)}) {mod_key} database {self.key}" )
			for element in self.getContents(mod):
				self.processCWElement(element,mod)

	def inlineScriptUnits( self, heavy, output_batch=None ):
		for dbe in self.sequence_manager.ordered_dbes():
			if output_batch is None or dbe.output_batch == output_batch:
				yield dbe.inlineScriptUnit(heavy)

	def masterInlineScriptUnits( self, heavy ):
		for output_batch in self.output_batches:
			if heavy:
				template = master_inline_script_unit_template_H
			else:
				template = master_inline_script_unit_template_L
			yield template.format( '/'.join(self.inline_script_path), output_batch )

	def iconUnits( self ):
		for element in self.db_elements:
			yield element.iconUnit()

	def loc_substitution(self,templates):
		for element in self.db_elements:
			yield from element.loc_substitution(templates)

	def fillTemplate( self, template ):
		for element in self.db_elements:
			yield element.fillTemplate(template)

	def mergeDuplicates( self ):
		for element in self.db_elements:
			if element.active:
				element.mergeDuplicates()
		self.db_elements = trim_dbes( self.db_elements )

	def order(self):
		if self.order_by is not None:
			self.db_elements.sort( key = lambda x:int(x.parameters[self.order_by]) )
		if self.reverse:
			self.db_elements.reverse()

	def write(self,heavy):
		return super().write(heavy=heavy)

	def forArrayLookup(self,mod:Mod,element:CWElement):
		for i in element.getArrayContentsElements(self.array_key):
			found_element = self.lookup(i.value,mod)
			if found_element is not None:
				found_element.metadata['caller'] = element
				yield found_element
			else:
				yield i

	def getSubelementsByName(self,mod:Mod,element:CWElement):
		for i in element.getElements(self.subelement_name):
			yield i

	def getSubelementsFromBlock(self,mod:Mod,element:CWElement):
		for i in element.getSublistContents(self.subelement_block):
			yield i

class numberedEntryGenerator(entryGenerator):
	def __init__(
		self,
		i,
		loc_templates=None,
		additional_templates=None,
		debug=False,
		icon_template=None,
	):
		self.count = i
		key = f"number_{str(i)}"
		super().__init__(
			key,
			singular=key,
			inline_script_path=['number',str(i)],
			loc_templates=loc_templates,
			additional_templates=additional_templates,
			can_write=True,
			top_level=True,
			debug=debug,
			icon_template=icon_template,
			output_batch_key = None,
		)

	def stri(self):
		for i in range(self.count):
			yield str(i)

	def inlineScriptUnits( self, heavy, output_batch=None ):
		for i in self.stri():
			cap_check_block = f"@[ ( ($cap$-{i}-0.5) + |($cap$-{i}-0.5)| ) %2 ]"
			parameter_block = f"\n\tindex = {i}"
			if heavy:
				script = inline_script_unit_template_H.format(parameter_block=parameter_block)
				yield conditional_script( script, cap_check_block )
			else:
				yield inline_script_unit_template_L.format(condition=f"@[ {cap_check_block} ]",parameter_block=parameter_block)

	def masterInlineScriptUnits( self, heavy ):
		if heavy:
			template = master_inline_script_unit_template_H
		else:
			template = master_inline_script_unit_template_L
		for output_batch in self.output_batches:
			yield template.format( '/'.join(self.inline_script_path), output_batch )

	def iconUnits( self ):
		for i in self.stri():
			icon_template = self.icon_template.replace( '<N>', i )
			yield sprite_unit_template.format( i, icon_template )

	def loc_substitution( self,templates ):
		for i in self.stri():
			yield from template_substitution(templates,'N',i)

	def fillTemplate( self, template ):
		for i in self.stri():
			yield template.replace( '<N>', i )




def getCaller(element):
	# if 'caller' in element.metadata:
		return element.metadata['caller']
	# else:
	# 	element.metadata['element_invalid'] = True
	# 	return element.parent()

def overwrite_precedence( element_1:CWElement, mod_1:Mod, element_2:CWElement, mod_2:Mod, ):
	if element_1.filename > element_2.filename:
		return True
	if element_2.filename > element_1.filename:
		return False
	if mod_1.inherits_from(mod_2):
		return True
	if mod_2.inherits_from(mod_2):
		return False
	# log( "overwrite depends on mod order for file {} mods {}, {}".format( element_1.filename, mod_1.key, mod_2.key ) )
	return True

def getTechBackground(tech:CWElement,mod,db):
	if tech.getValueBoolean("is_insight"):
		return "insight"
	elif tech.getValueBoolean("is_dangerous"):
		return "dangerous"
	elif tech.getValueBoolean("is_rare"):
		return "rare"
	else:
		return tech.getValue("area")
	
def getSign(trait:CWElement,mod,db):
	cost = trait.getValueBase("cost",default="0",resolve=True)
	cost = float(cost)
	if cost > 0:
		return "1"
	elif cost == 0:
		return "0"
	else:
		return "-1"

def exportBlock(output_key,str,output_filename,output_mode,input_element:CWElement,mod:Mod,db:CWDatabase):
	if output_mode in defined_triggers and str in defined_triggers[output_mode]:
		return defined_triggers[output_mode][str]
	already_exported = input_element.metadata.setdefault('exported_blocks',set())
	if not output_key in already_exported:
		already_exported.add(output_key)
		if output_mode == 'export_trigger':
			str = "optimize_memory\n"+str
			if not output_filename in exported_blocks:
				output_path = os.path.join( scripted_triggers_folder, output_filename+'.txt' )
				exported_blocks[output_filename] = exportDestination( output_path )
		if output_mode == 'export_value':
			str = "optimize_memory\n"+str
			if not output_filename in exported_blocks:
				output_path = os.path.join( script_values_folder, output_filename+'.txt' )
				exported_blocks[output_filename] = exportDestination( output_path )
		if output_mode == 'export_modifier':
			if not output_filename in exported_blocks:
				output_path = os.path.join( static_modifiers_folder, output_filename+'.txt' )
				exported_blocks[output_filename] = exportDestination( output_path )
			existing_key = exported_blocks[output_filename].getKeyForText(str,mod)
			if existing_key is not None:
				return existing_key
			else:
				output_key = f"{output_key}_{mod.key}"
			exported_modifier_names_file = open(exported_modifier_names_path,'a')
			em = " {}: \"${}$\"\n".format(output_key,db.primary_key(input_element,mod,db))
			exported_modifier_names_file.write( support_utf(em) )
			exported_modifier_names_file.close()
		output_object = exportedBlock(
			output_key,
			str,
			mod,
			input_element.filename,
			allow_conditional = ( output_mode != 'export_modifier' )
		)
		exported_blocks[output_filename].add(output_object)
		# CWElement.metadata['triggers_written'].append(input_key)
	if output_mode == 'export_value':
		return f'value:{output_key}'
	return output_key

def generateBlockString(input_element:CWElement,mod:Mod,db:CWDatabase,input_key,output_key=None,root_scope=None,from_scope=None,output_mode='export_trigger',government=False,convert_cw=None,ai_check=False,output_filename=None,default_base=1) -> str:
	if output_key is None:
		if output_mode == 'export_trigger':
			output_key = f"{db.singular}_{{}}_{input_key}_trigger"
		else:
			output_key = f"{db.singular}_{{}}_{input_key}"
	if convert_cw is None:
		if output_mode == 'export_modifier':
			convert_cw = cleanModifierBlock
		else:
			convert_cw = lambda x,_:x
	cw_list = cw.CWList()
	for block in input_element.getElements(input_key):
		if government:
			# print(block)
			cw_list += block.convertGovernmentTrigger().value
		else:
			cw_list += deepcopy(block.value)
	convert_cw(cw_list,input_element)
	if (output_mode=='export_value') and (len(cw_list)>0) and (not cw_list[0].name in ['base','weight']):
		cw_list.insert(0,CWElement('base',['='],default_base))
	if len(cw_list)==1 and root_scope is None and from_scope is None:
		if output_mode=='export_value' and cw_list[0].name in ['base','weight']:
			return cw_list[0].value
		elif output_mode=='export_trigger' and cw_list[0].value == 'yes':
			return cw_list[0].name
	blockstring = str(cw_list)
	# str = str.lower()
	if root_scope is not None:
		root_scope = f"${root_scope}|root$"
		blockstring = blockstring.replace('root',root_scope)
	if from_scope is not None:
		from_scope =  f"${from_scope}|from$"
		blockstring = blockstring.replace('from',from_scope)
	# for dlc in dlc_list:
	# 	dlc_check = 'host_has_dlc = '+cw.quoteIfNecessary(dlc)
	# 	str = str.replace( dlc_check.lower(), dlc_check )
	if output_mode == 'flatten':
		return blockstring.replace('\n',' ').replace('\t','')
	output_key = output_key.format( db.primary_key(input_element,mod,db) )
	if ai_check:
		blockstring = blockstring.replace('is_ai','$consider_ai|never$')
	if root_scope is not None:
		blockstring = "exists = {}\n{}".format(root_scope,blockstring)
	if from_scope is not None:
		blockstring = "exists = {}\n{}".format(from_scope,blockstring)
	if ai_check:
		blockstring = "[[consider_ai]  ]\n{}".format(blockstring)
	breakdown = str.split(' ')
	if len(breakdown) == 3 and breakdown[2] == 'yes':
		return breakdown[0]
	return exportBlock( output_key, blockstring, output_filename=output_filename, output_mode=output_mode, input_element=input_element, mod=mod, db=db )

def getYesNoTrigger(input_element:CWElement,mod:Mod,db:CWDatabase,input_key,output_key=None,root_scope=None,from_scope=None,default="never",output_filename='rst_exported_triggers'):
	if input_element.hasAttribute(input_key):
		subelement = input_element.getElement(input_key)
		if subelement.hasSubelements():
			return generateBlockString(input_element,mod,db,input_key,output_key,root_scope,from_scope,output_filename=output_filename)
		if cw.match( subelement.resolve(), 'yes' ):
			return "always"
		if cw.match( subelement.resolve(), 'no' ):
			return "never"
	return default

def getNumberOrValue(input_element:CWElement,mod:Mod,db:CWDatabase,input_key,output_key=None,root_scope=None,from_scope=None,default="0",output_filename='rst_exported_values'):
	if input_element.hasAttribute(input_key):
		subelement = input_element.getElement(input_key)
		if subelement.hasSubelements():
			return generateBlockString(input_element,mod,db,input_key,output_key,root_scope,from_scope,output_filename=output_filename,output_mode='export_value')
		else:
			return subelement.value
	return default

def getTraitType(trait:CWElement,mod,db):
	if trait.getArrayContentsFirst('allowed_archetypes') in ['ROBOT','MACHINE']:
		return 'robotic'
	if cw.match( trait.getValue('sapient',default='yes'), 'no' ):
		return 'presapient'
	potential_add_trigger = trait.getElement('species_potential_add')
	if cw.match( trait.getValue('advanced_trait'), 'yes' ):
		if cw.match( potential_add_trigger.getValue('always',default='yes'), 'no' ):
			return 'no_modification'
		return 'genetic_ascension'
	if trait.hasAttribute('species_potential_add'):
		if cw.match( potential_add_trigger.getValue('always',default='yes'), 'no' ):
			return 'no_modification'
		if potential_add_trigger.getElement('from').getValue('has_origin') == 'origin_overtuned':
			return 'overtuned'
		if cw.match( potential_add_trigger.getValue('can_add_cybernetic_traits'), 'yes' ):
			return 'cybernetic'
	if cw.match( trait.getValue('initial'), 'no' ):
		return 'special'
	return 'generic'

def getLeaderClass(trait:CWElement,mod,db):
	if trait.getElement("leader_trait").hasSubelements():
		return trait.getArrayContentsFirst("leader_trait")
	else:
		return trait.getValue("leader_trait")

def extractSprites(db:CWDatabase,mod:Mod):
	for sts in db.getCWData(mod.key).getElements('spriteTypes'):
		for element in sts.getElements('spriteType'):
			yield element

def getPortraits(db:CWDatabase,mod:Mod,portrait_set:CWElement):
	returned_portraits_names = []
	for portrait in portrait_set.getArrayContentsElements('portraits'):
		portrait_key = portrait.value
		if not portrait_key in returned_portraits_names:
			returned_portraits_names.append( portrait_key )
			yield portrait
	for cpg in portrait_set.getElements('conditional_portraits'):
		for portrait in cpg.getArrayContentsElements('portraits'):
			portrait_key = portrait.value
			if not portrait_key in returned_portraits_names:
				returned_portraits_names.append( portrait_key )
				yield portrait

def getNestedItems(db:CWDatabase,mod:Mod):
	for group in db.getCWData(mod.key).contents():
		if group.hasSubelements():
			for element in group.contents():
				if element.hasSubelements():
					yield element

def getPortraitTrigger(portrait:CWElement,mod:Mod,db:CWDatabase,input_key,output_key=None,nrp_value="always"):
	grandparent = portrait.parent().parent()
	if cw.match( grandparent.name, 'custom_portraits' ):
		return generateBlockString( grandparent, mod, db, input_key, output_key, output_mode='flatten' )
	else:
		for nrp in grandparent.getArrayContents('non_randomized_portraits'):
			if portrait.name == nrp:
				return nrp_value
		return "always"

def getTraditions(db:CWDatabase,mod:Mod,tradition_category:CWElement):
	base_tradition = db.lookup( tradition_category.getValue('adoption_bonus'), mod )
	if base_tradition is None:
		tradition_category.metadata['element_invalid']=True
	else:
		base_tradition.metadata['adopt']='yes'
		base_tradition.metadata['finish']='no'
		base_tradition.metadata['caller']=tradition_category
		yield base_tradition
		for swap in base_tradition.getElements('tradition_swap'):
			yield swap
		for base_tradition in db.forArrayLookup(mod,tradition_category):
			if base_tradition.hasSubelements():
				base_tradition.metadata['adopt']='no'
				base_tradition.metadata['finish']='no'
				base_tradition.metadata['tree_position']='sta'
				yield base_tradition
				for swap in base_tradition.getElements('tradition_swap'):
					yield swap
		base_tradition = db.lookup( tradition_category.getValue('finish_bonus'), mod )
		base_tradition.metadata['adopt']='no'
		base_tradition.metadata['finish']='yes'
		base_tradition.metadata['caller']=tradition_category
		yield base_tradition
		for swap in base_tradition.getElements('tradition_swap'):
			yield swap

swap_names = ['tradition_swap','technology_swap','swap_type']

def getSwappableName(element:CWElement,inherit_key):
	if not element.name in swap_names:
		return element.name
	elif cw.match( element.getValue(inherit_key), 'yes' ):
		return element.parent().name
	else:
		return element.getValue('name')

def getSwappableProperty(element:CWElement,base_value,swap_value):
	if element.name in swap_names:
		return swap_value
	else:
		return base_value

class SwapHandlerUnit():
	def __init__(self,swap_element:CWElement,mod,db,output_key,base_filename,position,root_scope="country"):
		self.swap_element = swap_element
		self.root_scope = root_scope
		self.trigger = generateBlockString(
			swap_element,
			mod,
			db,
			'trigger',
			output_key+"_raw_trigger",
			root_scope=root_scope,
			output_mode='export_trigger',
			output_filename=base_filename+"_raw_triggers",
		)
		weight = getNumberOrValue(
			swap_element,
			mod,
			db,
			'weight',
			output_key+"_weight",
			root_scope=root_scope,
			default="1",
			output_filename=base_filename+"_weights",
		)
		if weight == "no":
			weight = "1"
		self.weight = weight
		try:
			self.numeric_weight = float(weight)
		except:
			self.numeric_weight = None
		self.position = position

	def trigger_application(self):
		return "{} = {{ country = ${}|root$ }}".format(self.trigger,self.root_scope)

	def get_override_trigger( self, overriden=None ):
		base = self.trigger_application()
		if overriden is None:
			return base
		if (self.numeric_weight is not None) and (overriden.numeric_weight is not None):
			if self.numeric_weight > overriden.numeric_weight:
				return base
			elif self.numeric_weight < overriden.numeric_weight:
				return None
			elif self.position < overriden.position:
				return base
			elif self.position > overriden.position:
				return None
		override_template = """AND = {{\n\t{}\n\t\tcheck_variable_arithmetic = {{\n\t\t\twhich = {}\n\t\t\tvalue {}{} {}\n\t}}\n}}"""
		tie = '=' if (self.position < overriden.position) else ''
		if self.numeric_weight is None:
			return override_template.format( base, overriden.weight, '<', tie, self.weight )
		else:
			return override_template.format( base, self.weight, '>', tie, overriden.weight )

class SwapHandler():
	def __init__(self,mod,db,output_key,base_filename):
		self.db = db
		self.mod = mod
		self.base_filename = base_filename
		self.output_filename = base_filename + "_active_triggers"
		self.output_key = output_key
		self.setup = False

	def generate_triggers(self,root_element,swap_key,root_scope="country"):
		if not self.setup:
			self.setup = True
			self.units:dict[SwapHandlerUnit] = {}
			position = 0
			for swap_element in root_element.getElements(swap_key):
				swap_id = self.db.primary_key(swap_element,self.mod,self.db)
				self.units[swap_id] = SwapHandlerUnit(swap_element,self.mod,self.db,self.output_key,self.base_filename,position=position,root_scope=root_scope)
				u = self.units[swap_id]
				position += 1
			self.position = position

	def __str__(self):
		return f"SH[{self.db.key}-{self.did}]"
	
	def __repr__(self):
		return f"SH[{self.db.key}-{self.did}]"

	def swap_trigger(self,element):
		swap_id = self.db.primary_key(element,self.mod,self.db)
		if swap_id in self.units:
			positive_unit = self.units[swap_id]
			base_trigger = positive_unit.trigger # return if no overrides
			positive_trigger = positive_unit.trigger_application() + "\n" # return along with overrides
		else:
			positive_unit = None
			base_trigger = "always" # return if no overrides
			positive_trigger = "" # return along with overrides
		override_triggers = []
		for alt_id in self.units:
			if alt_id != swap_id:
				alt = self.units[alt_id]
				override = alt.get_override_trigger(positive_unit)
				if override is not None:
					override_triggers.append(override)
		if len(override_triggers) == 0:
			return base_trigger
		else:
			override_block = "NOR = {{\n\t{}\n}}".format(
				cw.indent( "\n".join(override_triggers) )
			)
			trigger = positive_trigger + override_block
			output_key = self.output_key.format( swap_id ) + "_active"
			return exportBlock( output_key, trigger, self.output_filename, 'export_trigger', element, self.mod, self.db  )

def getSwapTrigger(element:CWElement,mod:Mod,db:CWDatabase,swap_key,output_key,base_data_filename,root_scope="country"):
	parent = element.parent()
	root_element = parent or element
	swap_handlers = root_element.metadata.setdefault('swap_handlers',{})
	swap_handler = swap_handlers.setdefault(
		(mod.key,db.key),
		SwapHandler(mod,db,output_key,base_data_filename)
	)
	swap_handler.generate_triggers(root_element,swap_key,root_scope=root_scope)
	return swap_handler.swap_trigger(element)

def getAPTier(ap:CWElement,mod:Mod,db:CWDatabase):
	if ap.hasAttribute('possible'):
		for element in ap.getElement('possible').getElements('custom_tooltip'):
			if element.hasAttribute('num_ascension_perks'):
				ap_tier = int( element.getValue('num_ascension_perks') ) + 1
				return str(ap_tier)
	return '0'

def removeAPTier(cw_list:list[CWElement],parent:CWElement):
	for element in cw_list:
		if cw.match( element.name, 'custom_tooltip' ) and element.hasAttribute('num_ascension_perks'):
			cw_list.remove(element)
			return cw_list

def removeNegated(cw_list:list[CWElement],filter):
	for element in cw_list:
		if cw.match( element.name, 'not' ) or cw.match( element.name, 'nor' ):
			for subelement in element.value:
				if filter(subelement):
					element.value.remove(subelement)
					break
	for element in cw_list:
		if cw.match( element.name, 'not' ) or cw.match( element.name, 'nor' ):
			if len( element.value ) == 1:
				element.name = 'not'
			elif len( element.value ) == 0:
				cw_list.remove(element)
				return cw_list
	return cw_list

def removeNoSelfRestriction(cw_list:list[CWElement],parent:CWElement):
	filter = lambda x: cw.match( x.name, 'has_ascension_perk' ) and cw.match( x.value, parent.name )
	removeNegated(cw_list,filter)

def getAllowedOnSpecialColony(building:CWElement,modifier,trigger_type='potential'):
	if building.hasAttribute(trigger_type):
		for clause in building.getElement(trigger_type).getSublistElements('nor'):
			if cw.match( clause.name, 'has_modifier' ) and cw.match( clause.value, modifier ):
				return 'no'
		for clause in building.getElement(trigger_type).getSublistElements('not'):
			if cw.match( clause.name, 'has_modifier' ) and cw.match( clause.value, modifier ):
				return 'no'
	return 'yes'

def getRequiredCapitalTier(building:CWElement,mod:Mod,db:CWDatabase):
	tiers = { 'has_upgraded_capital':'1', 'has_major_upgraded_capital':'2', 'has_fully_upgraded_capital':'3', 'has_enigmatic_capital':'4', 'has_ascended_capital':'5' }
	for clause in building.getSublistElements('allow'):
		if clause.name in tiers:
			return tiers[clause.name]
	return '0'

def getOrbitalCounterpart(building:CWElement,mod:Mod,db:CWDatabase):
	for if_block in building.getElements('if'):
		for orbital_defence_block in if_block.getElements('orbital_defence'):
			for starbase_block in orbital_defence_block.getElements('starbase'):
				for nor_block in starbase_block.getElements('no'):
					if nor_block.hasAttribute('has_starbase_building'):
						return nor_block.getValue('has_starbase_building')
	return 'no'
		
def getBranchOfficeSubtype(building:CWElement,mod:Mod,db:CWDatabase):
	criminal_attribute = building.getElement('potential').getElement('branch_office_owner').getElement('is_criminal_syndicate')
	if criminal_attribute is not None:
		if cw.match( criminal_attribute.resolve(mod), 'yes' ):
			return "criminal_corp"
		elif cw.match( criminal_attribute.resolve(mod), 'no' ):
			return "non_criminal_corp"
	return 'no'

def cleanBuildingPotentialBlock(cw_list:list[CWElement],parent:CWElement):
	for modifier in ['resort_colony','slave_colony','crucible_colony']:
		filter = lambda x: cw.match( x.name, 'has_modifier' ) and cw.match( x.value, modifier )
		removeNegated(cw_list,filter)
	for clause in cw_list:
		if cw.match( clause.name, 'branch_office_owner' ) and clause.hasAttribute('is_criminal_syndicate'):
			clause.value.remove( clause.getElement('is_criminal_syndicate') )
			if len( clause.value ) == 0:
				cw_list.remove(clause)
				for element in cw_list:
					if cw.match( element.name, 'exists' ) and cw.match( element.value, 'branch_office_owner' ):
						cw_list.remove(element)
						break
				break
	return cw_list

def cleanModifierBlock(cw_list:list[CWElement],parent:CWElement):
	for word in ['description','description_parameters']:
		for element in cw_list:
			if cw.match( element.name, word ):
				cw_list.remove(element)
				break

def cleanBuildingPossibleBlock(cw_list:list[CWElement],parent:CWElement):
	for element in cw_list:
		if cw.match( element.name, 'num_pops' ):
			cw_list.remove(element)
			break
	for tier in ['has_upgraded_capital','has_major_upgraded_capital','has_fully_upgraded_capital','has_enigmatic_capital','has_ascended_capital']:
		for element in cw_list:
			if element.name == tier:
				cw_list.remove(element)
				break
	for if_block in cw_list:
		if (
			cw.match( if_block.name, 'if' )
			and len( if_block.getElement('limit').value ) == 1
			and cw.match( if_block.getElement('limit').getValue('exists'), 'orbital_defence' )
		):
			orbital_defence_block = if_block.getElement('orbital_defence')
			starbase_block = orbital_defence_block.getElement('starbase')
			if starbase_block.name != '':
				for filter in [lambda x:cw.match( x.name, 'has_starbase_building' ), lambda x:cw.match( x.name, 'is_starbase_building_building' ),]:
					removeNegated( starbase_block.value, filter )
				if len(starbase_block.value) == 0:
					orbital_defence_block.value.remove(starbase_block)
				if len(orbital_defence_block.value) == 1 and cw.match( orbital_defence_block.getValue('exists'), 'starbase' ):
					if_block.value.remove(orbital_defence_block)
				if len(if_block.value) == 1:
					cw_list.remove(if_block)
					break
	return cw_list

def removeDistrictSetRestriction(cw_list:list[CWElement],parent:CWElement):
	for clause in cw_list:
		if cw.match( clause.name, 'uses_district_set' ):
			cw_list.remove(clause)
			return cw_list
	return cw_list

def cleanColonyTypePotentialBlock(cw_list:list[CWElement],parent:CWElement):
	for condition in ['uses_district_set','has_modifier','is_special_colony_type','is_capital']:
		for clause in cw_list:
			if cw.match( clause.name, condition ):
				cw_list.remove(clause)
				break
	return cw_list

def getEdictStrategicResource(edict:CWElement,mod:Mod,db:CWDatabase):
	for potential_block in edict.getElements('potential'):
		for or_block in potential_block.getElements('or'):
			for resource_block in or_block.getElements('has_resource'):
				return resource_block.getValue('type')
	return 'no'

def cleanEdictPotentialBlock(cw_list:list[CWElement],parent:CWElement):
	for clause in cw_list:
		if cw.match( clause.name, 'has_technology' ):
			if clause.value in [ 'tech_planetary_unification', 'tech_ascension_theory' ]:
				cw_list.remove(clause)
			break
	for or_block in cw_list:
		if cw.match( or_block.name, 'or' ):
			if or_block.hasAttribute('has_resource'):
				or_block.value.remove( or_block.getElement('has_resource') )
				for condition in or_block.getElements('has_edict'):
					if condition.value == parent.name:
						or_block.value.remove(condition)
						if len( or_block.value ) == 0:
							cw_list.remove(or_block)
						return cw_list
				return cw_list
	return cw_list

def cleanStarbaseBuildingPotentialBlock(cw_list:list[CWElement],parent:CWElement):
	for clause in cw_list:
		if cw.match( clause.name, 'is_orbital_ring' ) and cw.match( clause.value, 'yes' ):
			cw_list.remove(clause)
			break
	for owner_block in cw_list:
		if cw.match( owner_block.name, 'owner' ):
			if owner_block.hasAttribute('has_technology'):
				owner_block.value.remove( owner_block.getElement('has_technology') )
				if len( owner_block.value ) == 0:
					cw_list.remove(owner_block)
				return cw_list
	return cw_list

def cleanStarbaseModulePotentialBlock(cw_list:list[CWElement],parent:CWElement):
	for clause in cw_list:
		if cw.match( clause.name, 'is_orbital_ring' ):
			cw_list.remove(clause)
			break
	for owner_block in cw_list:
		if cw.match( owner_block.name, 'owner' ):
			if owner_block.hasAttribute('has_technology'):
				owner_block.value.remove( owner_block.getElement('has_technology') )
				if len( owner_block.value ) == 0:
					cw_list.remove(owner_block)
				return cw_list
	return cw_list

def getCivicPotentialType(civic:CWElement,mod:Mod,db:CWDatabase):
	potential_str = generateBlockString(civic,mod,db,'potential',government=True,output_mode='flatten')
	if potential_str.lower() in civic_potential_types:
		return civic_potential_types[potential_str.lower()]
	elif potential_str.lower().startswith("or = { or = { has_authority = auth_bugged_corporate_democratic has_authority = auth_corporate has_authority = auth_bugged_corporate_imperial } and = { has_civic = civic_galactic_sovereign_megacorp"):
		return 'corporate'
	elif potential_str.lower().startswith("nor = { has_authority = auth_bugged_corporate_democratic has_authority = auth_corporate has_authority = auth_bugged_corporate_imperial } not = { has_ethic = ethic_gestalt_consciousness }"):
		return 'regular'
	return 'special'

def getEspionageCategory2(operation:CWElement,mod:Mod,db:CWDatabase):
	categories = operation.getElement('categories').value
	if len(categories) > 1:
		return categories[1].name
	else:
		return 'no'

def cleanTraitPotentialAddBlock(cw_list:list[CWElement],parent:CWElement):
	for trigger in ['can_do_advanced_gene_modding','can_add_cybernetic_traits',]:
		for clause in cw_list:
			if cw.match( clause.name, trigger ):
				cw_list.remove(clause)
				break
	return cw_list

def cleanTraitPossibleRemoveBlock(cw_list:list[CWElement],parent:CWElement):
	for trigger in ['can_remove_beneficial_genetic_traits','can_remove_cybernetic_traits','can_remove_overtuned_traits','can_remove_presapient_genetic_traits',]:
		for clause in cw_list:
			if cw.match( clause.name, trigger ):
				cw_list.remove(clause)
				break
	return cw_list

def getBaseTrait( trait:CWElement, mod:Mod, db:CWDatabase ):
	while True:
		if trait.hasAttribute('replaces'):
			lookup_key = trait.getArrayContentsFirst('replaces')
			trait = db.lookup( lookup_key, mod )
		else:
			return trait.name

def getTraitTier( trait:CWElement, mod:Mod, db:CWDatabase ):
	icon = trait.getElement('icon')
	if icon.hasAttribute('layer'):
		for layer in icon.getElements('layer'):
			if layer.getValue('icon') == 'GFX_trait_tier_3':
				return '3'
			elif layer.getValue('icon') == 'GFX_trait_tier_2':
				return '2'
			elif layer.getValue('icon') == 'GFX_trait_tier_1':
				return '1'
		for layer in icon.getElements('icon'):
			if layer.resolve(mod) == 'GFX_trait_tier_3':
				return '3'
			elif layer.resolve(mod) == 'GFX_trait_tier_2':
				return '2'
			elif layer.resolve(mod) == 'GFX_trait_tier_1':
				return '1'
	return 'no'

def getSituationStages( db:CWDatabase,mod:Mod,situation:CWElement ):
	for stage in situation.getArrayContents('stages'):
		yield stage

def getSituationEnd( situation:CWElement, mod:Mod, db:CWDatabase ):
	for stage in situation.getArrayContents('stages'):
		end = stage.getValue('end')
	return end

def rightsDatabase(name,name_long,folder,icon):
	return CWDatabase(
		key=f'species_rights_{name}',
		singular=f'species_right_{name}',
		input_folder=in_common('species_rights',folder),
		inline_script_path=["right",name],
		loc_templates=[
			(f"inspect_right_<right>","$SPECIES_RIGHT_<right_category>$: $<right>$"),
		],
		primary_key='right',
		script_params={
			'right_category':{'val':lambda element,mod,db:name_long,},
			'right_icon':{'val':lambda element,mod,db:icon,},
			'right':{'val':lambda element,mod,db:element.name,},
		},
	)

def getSwaps(db:CWDatabase,mod:Mod,parent:CWElement):
	yield parent
	yield from db.getSubelementsByName(mod,parent)

def defaultToParent(element:CWElement,attribute:str):
	if element.hasAttribute(attribute):
		return element
	else:
		return element.parent()

def get_tech_cat_area( element:DBElement, mod:Mod, _ ):
	total = 0.0
	areas = {'society':0.0,'engineering':0.0,'physics':0.0}
	for tech_swap in databases['technology_swaps'].db_elements:
		if tech_swap.parameters['category'] == element.name:
			areas[tech_swap.parameters['area']] += 1.0
			total += 1.0
	if total == 0:
		return "unused"
	for area in areas:
		portion = areas[area]/total
		if portion > 0.65:
			return area
	return "mixed"


databases:dict[str,entryGenerator] = {
	'sprites':CWDatabase(
		key='sprites',
		primary_key='sprite',
		get_contents=extractSprites,
		can_write=False,
		input_folder='interface',
		file_suffix='.gfx',
		debug=True,
		script_params={
			'sprite':{'val':lambda element,mod,db:element.getValue('name'),},
			'texturefile':{'val':lambda element,mod,db:element.getValue('texturefile'),},
		},
	),
	'strategic_resources':CWDatabase(
		key='strategic_resources',
		additional_templates=[('resource_scripted_loc','utf-8'),],
		loc_templates=[
			("inspector_resource_line_<resource>","£<resource>£[event_target:inspectee.Get<resource>StockpileColor][event_target:inspectee.inspection_<resource>_stockpile]§!  [event_target:inspectee.Get<resource>IncomeSign][event_target:inspectee.inspection_<resource>_income])§!"),
			("unavailable_resource_line_<resource>","£<resource>£???  (???/month)"),
		],
		primary_key='resource',
		filter=lambda x:not x.name in ['time','menace'],
		script_params={
			'resource':{'val':lambda element,mod,db:element.name,},
			'category':{'val':lambda element,mod,db:element.getValue('category'),},
			'visibility_prerequisite':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'visibility_prerequisite',root_scope='country',output_filename='resource_triggers'),},
			# 'tradable':{'val':lambda element,mod,db:element.getValue('tradable'),},
			# 'market_amount':{'val':lambda element,mod,db:element.getValue('market_amount'),},
			# 'ai_weight':{'val':lambda element,mod,db:element.getElement('ai_weight').getValue('weight'),},
			# 'prereq_tech':{'val':lambda element,mod,db:element.getArrayContentsFirst('prerequisites'),},
			# 'has_prereqs_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('prerequisites','has_technology',mode='AND'),},
		},
	),
	'subject_types':CWDatabase(
		key='subject_types',
		primary_key='subject_type',
		filter=lambda x:not x.hasAttribute('parent'),
		input_folder=in_common('agreement_presets'),
		script_params={
			'subject_type':{'val':lambda element,mod,db:element.name,'index':'subject_type'},
			'icon':{'val':lambda element,mod,db:element.getValue('icon'),},
			# 'specialist_type':{'val':lambda element,mod,db:element.getValue('specialist_type',),},
			'hidden':{'val':lambda element,mod,db:element.getValue('hidden'),},
			# 'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential', 'can_propose_{}_agreement', root_scope='subject',from_scope='overlord'),},
		},
	),
	'agreement_presets':CWDatabase(
		key='agreement_presets',
		primary_key='preset',
		output_batch_key = 'subject_type',
		script_params={
			'preset':{'val':lambda element,mod,db:element.name,},
			'hidden':{'val':lambda element,mod,db:element.getValue('hidden'),},
			'subject_type':{'val':lambda element,mod,db:element.getValue('parent',default=element.name),'foreign_key':('subject_types','subject_type_',['icon'])},
			'is_base':{'val':lambda element,mod,db:not element.hasAttribute('parent')},
		},
	),
	'agreement_terms':CWDatabase(
		key='agreement_terms',
		primary_key='term',
		script_params={
			'term':{'val':lambda element,mod,db:element.name,},
			'term_type':{'val':lambda element,mod,db:element.getValue('term_type'),},
			'hidden':{'val':lambda element,mod,db:element.getValue('hidden'),},
		},
	),
	'agreement_term_values':CWDatabase(
		key='agreement_term_values',
		loc_templates=[
			("inspect_termv_<term>_<value>","$<term>$: §Y$<value>$§!"),
		],
		primary_key='value',
		output_batch_key='term',
		script_params={
			'value':{'val':lambda element,mod,db:element.name,},
			'term':{'val':lambda element,mod,db:element.getValue('term'),'foreign_key':('agreement_terms','',['term_type','hidden']),},
			# 'monthly_loyalty':{'val':lambda element,mod,db:element.getElement('target_modifier').getValue('monthly_loyalty',default='0'),},
			# 'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',root_scope='country'),},
			# 'possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'possible',root_scope='country'),},
		},
	),
	# 'anomaly_categories':CWDatabase(
	# 	key='anomaly_categories',
	# 	singular='anomaly_category',
	# 	primary_key='anomaly_cat',
	# 	script_params={
	# 		'anomaly_cat':{'val':lambda element,mod,db:element.name,},
	# 		'desc':{'val':lambda element,mod,db:element.getValue('desc'),},
	# 		'picture':{'val':lambda element,mod,db:element.getValue('picture'),},
	# 		'spawn_chance':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'spawn_chance',output_mode='export_value',output_filename='anomaly_cat_weights'),},
	# 	},
	# ),
	# 'archaeological_site_types':CWDatabase(
	# 	key='archaeological_site_types',
	# 	primary_key='site_type',
	# 	script_params={
	# 		'site_type':{'val':lambda element,mod,db:element.name,},
	# 	},
	# ),
	# 'army_types':CWDatabase(
	# 	key='army_types',
	# 	input_folder="common\\armies",
	# 	primary_key='army_type',
	# 	script_params={
	# 		'army_type':{'val':lambda element,mod,db:element.name,},
	# 		'icon':{'val':lambda element,mod,db:element.getValue('icon'),},
	# 		'defensive':{'val':lambda element,mod,db:element.getValue('defensive'),},
	# 		'pop_spawned':{'val':lambda element,mod,db:element.getValue('is_pop_spawned'),},
	# 		'pop_limited':{'val':lambda element,mod,db:element.getValue('pop_limited',default='yes'),},
	# 		'has_species':{'val':lambda element,mod,db:element.getValue('has_species',default='yes'),},
	# 		'has_morale':{'val':lambda element,mod,db:element.getValue('has_morale',default='yes'),},
	# 		'health':{'val':lambda element,mod,db:element.getValue('health',default='1'),},
	# 		'damage':{'val':lambda element,mod,db:element.getValue('damage',default='1'),},
	# 		'morale':{'val':lambda element,mod,db:element.getValue('morale',default='-1'),},
	# 		'morale_damage':{'val':lambda element,mod,db:element.getValue('morale_damage',default='-1'),},
	# 		'collateral_damage':{'val':lambda element,mod,db:element.getValue('collateral_damage',default='1'),},
	# 		'war_exhaustion':{'val':lambda element,mod,db:element.getValue('war_exhaustion',default='1'),},
	# 		'prereq_tech':{'val':lambda element,mod,db:element.getArrayContentsFirst('prerequisites'),},
	# 		'has_prereqs_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('prerequisites','has_technology',mode='AND'),},
	# 		'minerals_cost':{'val':lambda element,mod,db:element.getElement('resources').getElement('cost').getValue('minerals',default='0'),},
	# 		'energy_upkeep':{'val':lambda element,mod,db:element.getElement('resources').getElement('upkeep').getValue('energy',default='0'),},
	# 		'potential_country_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential_country','can_recruit_{}',root_scope='country'),},
	# 		'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential','can_recruit_{}_on_planet',root_scope='planet',from_scope='species'),},
	# 	},
	# ),
	'ascension_perks':CWDatabase(
		key='ascension_perks',
		primary_key='ascension_perk',
		script_params={
			'ascension_perk':{'val':lambda element,mod,db:element.name,},
			# 'required_ap_count':{'val':getAPTier,},
			# 'modifier':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'modifier',output_mode='export_modifier'),},
			# 'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',root_scope='country',convert_cw=removeNoSelfRestriction),},
			# 'possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'possible',root_scope='country',convert_cw=removeAPTier),},
		},
	),
	'astral_actions':CWDatabase(
		key='astral_actions',
		primary_key='action',
		non_expanded_blocks=['allow_unlock'],
		script_params={
			'action':{'val':lambda element,mod,db:element.name,},
			'picture':{'val':lambda element,mod,db:element.getValue('picture'),},
			'unlock_threshold':{'val':lambda element,mod,db:element.getValue('unlock_threshold',default='0'),},
			'allow_unlock':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'allow_unlock',output_mode='flatten'),},
		},
	),
	# 'bombardment_stances':CWDatabase(
	# 	key='bombardment_stances',
	# 	primary_key='bombardment_stance',
	# 	script_params={
	# 		'bombardment_stance':{'val':lambda element,mod,db:element.name,},
	# 		'stop_when_armies_dead':{'val':lambda element,mod,db:element.getValue('stop_when_armies_dead'),},
	# 		'abduct_pops':{'val':lambda element,mod,db:element.getValue('abduct_pops'),},
	# 		'planet_damage':{'val':lambda element,mod,db:element.getValue('planet_damage'),},
	# 		'army_damage':{'val':lambda element,mod,db:element.getValue('army_damage'),},
	# 		'min_pops_to_kill_pop':{'val':lambda element,mod,db:element.getValue('min_pops_to_kill_pop'),},
	# 		'kill_pop_chance':{'val':lambda element,mod,db:element.getElement('kill_pop_chance').getValue('base'),},
	# 		'prereq_tech':{'val':lambda element,mod,db:element.getArrayContentsFirst('prerequisites'),},
	# 	},
	# ),
	'buildings':CWDatabase(
		key='buildings',
		primary_key='building',
		icon_template = "gfx/interface/icons/buildings/<icon>.dds",
		script_params={
			'building':{'val':lambda element,mod,db:element.name,},
			# 'icon':{'val':lambda element,mod,db:element.getValue('icon',default=x.name),},
			# 'owner_type':{'val':lambda element,mod,db:element.getValue('owner_type'),},
			# 'branch_office_sybtype':{'val':getBranchOfficeSubtype,},
			# 'category':{'val':lambda element,mod,db:element.getValue('category'),},
			# 'capital':{'val':lambda element,mod,db:element.getValue('capital'),},
			# 'can_build':{'val':lambda element,mod,db:element.getValue('can_build',default='yes'),},
			# 'can_demolish':{'val':lambda element,mod,db:element.getValue('can_demolish',default='yes'),},
			# 'can_be_ruined':{'val':lambda element,mod,db:element.getValue('can_demolish',default='yes'),},
			# 'can_be_disabled':{'val':lambda element,mod,db:element.getValue('can_demolish',default='yes'),},
			# 'base_buildtime':{'val':lambda element,mod,db:element.getValue('base_buildtime',default='0'),},
			# 'upgrade':{'val':lambda element,mod,db:element.getArrayContentsFirst('upgrades'),},
			# 'upgrade_from':{'val':lambda element,mod,db:z.lookup(x.name, y, attribute='upgrade', default='no').name,},
			# 'prereq_tech':{'val':lambda element,mod,db:element.getArrayContentsFirst('prerequisites'),},
			# 'has_prereqs_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('prerequisites','has_technology',mode='AND'),},
			# 'minerals_cost':{'val':lambda element,mod,db:element.getElement('resources').getElement('cost').getValue('minerals',default='0'),},
			# 'energy_upkeep':{'val':lambda element,mod,db:element.getElement('resources').getElement('upkeep').getValue('energy',default='0'),},
			# 'allow_on_resort_colony':{'val':lambda element,mod,db:getAllowedOnSpecialColony(x,'resort_colony'),},
			# 'allow_on_slave_colony':{'val':lambda element,mod,db:getAllowedOnSpecialColony(x,'slave_colony'),},
			# 'allow_on_crucible_colony':{'val':lambda element,mod,db:getAllowedOnSpecialColony(x,'crucible_colony'),},
			# 'minimum_pops':{'val':lambda element,mod,db:element.getElement('allow').getValue('num_pops'),},
			# 'required_capital_level':{'val':getRequiredCapitalTier,},
			# 'orbital_counterpart':{'val':getOrbitalCounterpart,},
			# 'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',root_scope='planet',ai_check=True),},
			# 'possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'allow',root_scope='planet',ai_check=True),},
		},
	),
	'districts':CWDatabase(
		key='districts',
		primary_key='district',
		icon_template = "gfx/interface/icons/districts/<icon>.dds",
		script_params={
			'district':{'val':lambda element,mod,db:element.name,},
			# 'icon':{'val':lambda element,mod,db:element.getValue('icon',default=x.name),},
			# 'can_demolish':{'val':lambda element,mod,db:element.getValue('can_demolish',default='yes'),},
			# 'can_be_ruined':{'val':lambda element,mod,db:element.getValue('can_demolish',default='yes'),},
			# 'can_be_disabled':{'val':lambda element,mod,db:element.getValue('can_demolish',default='yes'),},
			# 'base_buildtime':{'val':lambda element,mod,db:element.getValue('base_buildtime',default='0'),},
			# 'prereq_tech':{'val':lambda element,mod,db:element.getArrayContentsFirst('prerequisites'),},
			# 'has_prereqs_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('prerequisites','has_technology',mode='AND'),},
			# 'minerals_cost':{'val':lambda element,mod,db:element.getElement('resources').getElement('cost').getValue('minerals',default='0'),},
			# 'energy_upkeep':{'val':lambda element,mod,db:element.getElement('resources').getElement('upkeep').getValue('energy',default='0'),},
			# 'allow_on_slave_colony':{'val':lambda element,mod,db:getAllowedOnSpecialColony(x,'slave_colony',trigger_type='allow'),},
			# 'district_set':{'val':lambda element,mod,db:element.getElement('potential').getValue('uses_district_set',default='no'),},
			# 'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',root_scope='planet',ai_check=True),},
		},
	),
	# 'casus_belli':CWDatabase(
	# 	key='casus_belli',
	# 	singular="casus_belli",
	# 	primary_key='casus_belli',
	# 	script_params={
	# 		'casus_belli':{'val':lambda element,mod,db:element.name,},
	# 	},
	# ),
	# 'colony_types':CWDatabase(
	# 	key='colony_types',
	# 	primary_key='colony_type',
	# 	script_params={
	# 		'colony_type':{'val':lambda element,mod,db:element.name,},
	# 		'icon':{'val':lambda element,mod,db:element.getValue('icon'),},
	# 		'capital':{'val':lambda element,mod,db:element.getElement('potential').getValue('is_capital'),},
	# 		'required_modifier':{'val':lambda element,mod,db:element.getElement('potential').getValue('has_modifier'),},
	# 		'nonstandard_district_set':{'val':lambda element,mod,db:element.getElement('potential').getValue('uses_district_set',default='no'),},
	# 		'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',root_scope='planet'),},
	# 	},
	# ),
	'council_agendas':CWDatabase(
		key='council_agendas',
		primary_key='agenda',
		loc_templates=[
			("inspect_agenda_<agenda>_complete","$council_agenda_<agenda>_name$ - §Y[inspectee.inspection_agenda_<agenda>_days_left]§! days remaining"),
			("inspect_agenda_<agenda>_in_progress","$council_agenda_<agenda>_name$ - §Y[inspectee.GetAgendaProgress]%§! complete"),
		],
		script_params={
			'agenda':{'val':lambda element,mod,db:element.name,},
			# 'cost':{'val':lambda element,mod,db:element.getValue('agenda_cost'),},
			# 'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',root_scope='country'),},
			# 'allow_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'allow',root_scope='country'),},
			'finish_modifier':{'val':lambda element,mod,db:element.getValue('finish_modifier'),},
		},
	),
	'deposit_categories':CWDatabase(
		key='deposit_categories',
		singular = "deposit_category",
		primary_key='deposit_category',
		script_params={
			'deposit_category':{'val':lambda element,mod,db:element.name,},
			'blocker':{'val':lambda element,mod,db:element.getValue('blocker'),},
			'important':{'val':lambda element,mod,db:element.getValue('important'),},
		},
	),
	'colony_deposit_types':CWDatabase(
		key='colony_deposit_types',
		input_folder=in_common('deposits'),
		filter=lambda x:cw.match( x.getValue('is_for_colonizable'), 'yes' ),
		primary_key='deposit_type',
		# icon_template = "gfx/interface/icons/deposits/<icon>.dds",
		output_batch_key='category',
		script_params={
			'deposit_type':{'val':lambda element,mod,db:element.name,},
			# 'icon':{'val':lambda element,mod,db:element.getValue('icon',default=x.name),},
			'category':{'val':lambda element,mod,db:element.getValue('category'),'foreign_key':('deposit_categories','',['blocker'])},
			# 'prereq_tech':{'val':lambda element,mod,db:element.getArrayContentsFirst('prerequisites'),},
			# 'has_prereqs_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('prerequisites','has_technology',mode='AND'),},
			# 'natural_blocker':{'val':lambda element,mod,db:cw.to_yesno( cw.match( x.getElement('resources').getValue('category'), 'deposit_blockers_natural' ) ),},
			# 'energy_cost':{'val':lambda element,mod,db:element.getElement('resources').getElement('cost').getValue('energy',default='0'),},
		},
	),
	'orbital_deposit_types':CWDatabase(
		key='orbital_deposit_types',
		input_folder=in_common('deposits'),
		filter=lambda x:cw.match( x.getValue('is_for_colonizable'), 'no' ) and not (x.name=='d_null_deposit'),
		primary_key='deposit_type',
		script_params={
			'deposit_type':{'val':lambda element,mod,db:element.name,},
			# 'resource':{'val':lambda element,mod,db:element.getElement('resources').getArrayContentsFirst('produces'),},
			# 'research_station':{'val':lambda element,mod,db:cw.to_yesno( cw.match (x.getValue('station'), 'research_station' ) ),},
		},
	),
	'edicts':CWDatabase(
		key='edicts',
		primary_key='edict',
		script_params={
			'edict':{'val':lambda element,mod,db:element.name,},
			'icon':{'val':lambda element,mod,db:element.getValue('icon'),},
			# 'length':{'val':lambda element,mod,db:element.getValue('length'),},
			# 'unity_upkeep':{'val':lambda element,mod,db:element.getElement('resources').getElement('upkeep').getValue('unity',default='0'),},
			# 'is_campaign':{'val':lambda element,mod,db:cw.to_yesno( cw.match( x.getElement('potential').getValue('has_technology'), 'tech_planetary_unification' ) ),},
			# 'is_ambition':{'val':lambda element,mod,db:cw.to_yesno( cw.match( x.getElement('potential').getValue('has_technology'), 'tech_ascension_theory' ) ),},
			# 'strategic_resource':{'val':getEdictStrategicResource,},
			# 'is_sacrifice':{'val':lambda element,mod,db:cw.to_yesno( 'sacrifice' in x.name ),},
			# 'modifier':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'modifier',output_mode='export_modifier'),},
			# 'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',root_scope='country'),},
			# 'possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'allow',root_scope='country'),},
		},
	),
	# 'espionage_operation_types':CWDatabase(
	# 	key='espionage_operation_types',
	# 	primary_key='operation_type',
	# 	script_params={
	# 		'operation_type':{'val':lambda element,mod,db:element.name,},
	# 		'primitive_target':{'val':lambda element,mod,db:element.getElement('potential').getElement('target').getValue('is_primitive'),},
	# 		'spy_power_cost':{'val':lambda element,mod,db:element.getValue('spy_power_cost',default='0'),},
	# 		'operation_category':{'val':lambda element,mod,db:element.getArrayContentsFirst('categories'),},
	# 		'intel_category':{'val':getEspionageCategory2,},
	# 		'influence_cost':{'val':lambda element,mod,db:element.getElement('resources').getElement('cost').getValue('influence',default='0'),},
	# 		'energy_upkeep':{'val':lambda element,mod,db:element.getElement('resources').getElement('upkeep').getValue('energy',default='0'),},
	# 	},
	# ),
	# 'event_chains':CWDatabase(
	# 	key='event_chains',
	# 	primary_key='event_chain',
	# 	icon_template = "<icon>",
	# 	script_params={
	# 		'event_chain':{'val':lambda element,mod,db:element.name,},
	# 		'icon':{'val':lambda element,mod,db:element.getValue('icon'),},
	# 	},
	# ),
	'federation_laws':CWDatabase(
		key='federation_laws',
		primary_key='law',
		array_key='laws',
		output_batch_key='law_category',
		script_params={
			'law':{'val':lambda element,mod,db:element.name,},
			# 'required_centralization':{'val':lambda element,mod,db:element.getElement('required_centralization').getValue('base',default='0'),},
			# 'cohesion_growth':{'val':lambda element,mod,db:element.getValue('cohesion_growth',default='0'),},
			'law_category':{'val':lambda element,mod,db:getCaller(element).name,'foreign_key':('federation_law_categories','',[]),},
		},
		top_level=False,
	),
	'federation_law_categories':CWDatabase(
		key='federation_law_categories',
		singular='federation_law_category',
		primary_key='law_category',
		script_params={
			'law_category':{'val':lambda element,mod,db:element.name,},
		},
		subunits=['federation_laws',]
	),
	'federation_types':CWDatabase(
		key='federation_types',
		primary_key='federation_type',
		script_params={
			'federation_type':{'val':lambda element,mod,db:element.name,'index':'federation_type'},
			'icon':{'val':lambda element,mod,db:element.getValue('icon'),},
			# 'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',root_scope='country'),},
			# 'possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'allow',root_scope='country'),},
		},
	),
	# 'galactic_focuses':CWDatabase(
	# 	key='galactic_focuses',
	# 	singular='galactic_focus',
	# 	primary_key='galactic_focus',
	# 	script_params={
	# 		'galactic_focus':{'val':lambda element,mod,db:element.name,},
	# 		'icon':{'val':lambda element,mod,db:element.getValue('icon'),},
	# 	},
	# ),
	'councilors':CWDatabase(
		key='councilors',
		input_folder=in_common('governments','councilors'),
		primary_key='councilor',
		loc_templates=[
			("inspect_councilor_<councilor>","    $<councilor>$:  §H[inspectee_<councilor>.GetName]§!"),
			("inspect_node_<councilor>","    §H[inspectee_<councilor>.GetName]§!"),
		],
		script_params={
			'councilor':{'val':lambda element,mod,db:element.name,},
			'councilor_icon':{'val':lambda element,mod,db:element.getValue( 'icon', default='GFX_'+element.getValue('civic')+'_icon_rst' ),},
			# 'councilor_possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'possible'),},
			# 'councilor_leader_possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'is_leader_possible'),},
			# 'councilor_modifier':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'modifier',output_mode='export_modifier'),},
		},
	),
	'authorities':CWDatabase(
		key='authorities',
		singular='authority',
		input_folder=in_common('governments','authorities'),
		primary_key='authority',
		icon_template = "gfx/interface/icons/governments/authorities/<authority>.dds",
		script_params={
			'authority':{'val':lambda element,mod,db:element.name,},
			# 'can_reform':{'val':lambda element,mod,db:element.getValue('can_reform'),},
			# 'has_heir':{'val':lambda element,mod,db:element.getValue('has_heir'),},
			# 'election_term_years':{'val':lambda element,mod,db:element.getValue('election_term_years',default='-1'),},
			# 'can_have_emergency_elections':{'val':lambda element,mod,db:element.getValue('can_have_emergency_elections'),},
			# 'emergency_election_cost':{'val':lambda element,mod,db:element.getValue('emergency_election_cost',default='-1'),},
			'playable_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'playable',output_filename='authority_triggers'),},
			'potential':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',government=True,output_mode='flatten'),},
			'possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'possible',government=True,output_filename='authority_triggers'),},
			# 'councilor':{'val':lambda element,mod,db:element.getValue('ruler_council_position'),'foreign_key':'councilors',},
		},
	),
	'civics':CWDatabase(
		key='civics',
		input_folder=in_common('governments','civics'),
		filter=lambda x:cw.match( x.getValue('is_origin'), 'no' ),
		primary_key='civic',
		icon_template = "<icon>",
		script_params={
			'civic':{'val':lambda element,mod,db:element.name,},
			'icon':{'val':lambda element,mod,db:element.getValue("icon",default="gfx/interface/icons/governments/civics/{}.dds".format(element.name))},
			'playable_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'playable',output_filename='civic_triggers'),},
			'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',government=True,output_mode='flatten'),},
			'potential_type':{'val':getCivicPotentialType,},
			'possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'possible',government=True,output_filename='civic_triggers'),},
			'trait':{'val':lambda element,mod,db:element.getElement("traits").getValue("trait"),'foreign_key':('species_traits','trait_',['cost','cost_sign','initial','randomized','no_opposites_trigger']),},
			'has_secondary_species':{'val':lambda element,mod,db:cw.to_yesno( element.hasAttribute('has_secondary_species') ),},
			'secondary_species':{'val':lambda element,mod,db:element.getElement("has_secondary_species").getValue("title"),},
			'secondary_species_trait':{'val':lambda element,mod,db:element.getElement("has_secondary_species").getElement("traits").getValue("trait"),},
			'starting_colony':{'val':lambda element,mod,db:element.getValue("starting_colony"),'foreign_key':('habitable_planet_classes','starting_colony_',['initial']),},
			'pickable_at_start':{'val':lambda element,mod,db:element.getValue("pickable_at_start",default='yes'),},
			'habitability_preference':{'val':lambda element,mod,db:element.getValue("habitability_preference"),'foreign_key':('habitable_planet_classes','ideal_pc_',['initial']),},
			'random_weight':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'random_weight',output_mode='export_value',output_filename='civic_weights'),},
			# 'modifier':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'modifier',output_mode='export_modifier'),},
		},
	),
	'origins':CWDatabase(
		key='origins',
		input_folder=in_common('governments','civics'),
		additional_templates=[('origin_tooltip','utf-8-sig'),],
		filter=lambda x:cw.match( x.getValue('is_origin'), 'yes' ),
		primary_key='origin',
		icon_template = "<icon>",
		script_params={
			'origin':{'val':lambda element,mod,db:element.name,},
			'icon':{'val':lambda element,mod,db:element.getValue("icon",default="gfx/interface/icons/governments/civics/{}.dds".format(element.name))},
			'playable_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'playable',output_filename='origin_triggers'),},
			'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',government=True,output_mode='flatten'),},
			'initial':{'val':lambda element,mod,db:element.getElement('potential').getValue('always',default='yes'),},
			'possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'possible',government=True,output_filename='origin_triggers'),},
			'trait':{'val':lambda element,mod,db:element.getElement("traits").getValue("trait"),'foreign_key':('species_traits','trait_',['cost','cost_sign','initial','randomized','no_opposites_trigger']),},
			'has_secondary_species':{'val':lambda element,mod,db:cw.to_yesno( element.hasAttribute('has_secondary_species') ),},
			'secondary_species':{'val':lambda element,mod,db:element.getElement("has_secondary_species").getValue("title"),},
			'secondary_species_trait':{'val':lambda element,mod,db:element.getElement("has_secondary_species").getElement("traits").getValue("trait"),},
			'starting_colony':{'val':lambda element,mod,db:element.getValue("starting_colony"),'foreign_key':('habitable_planet_classes','starting_pc_',['initial']),},
			'habitability_preference':{'val':lambda element,mod,db:element.getValue("habitability_preference"),'foreign_key':('habitable_planet_classes','ideal_pc_',['initial']),},
			'custom_initializers':{'val':lambda element,mod,db:cw.to_yesno( element.hasAttribute('initializers') ),},
			'max_once_global':{'val':lambda element,mod,db:element.getValue("max_once_global"),},
			'advanced_start':{'val':lambda element,mod,db:element.getValue("advanced_start"),},
			'modifier':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'modifier',output_mode='export_modifier',output_filename='origin_effects'),},
			'random_weight':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'random_weight',output_mode='export_value',output_filename='origin_weights'),},
			'preferred_planet_class_neighbor':{'val':lambda element,mod,db:element.getValue("preferred_planet_class_neighbor",default='no'),},
			'non_colonizable_planet_class_neighbor':{'val':lambda element,mod,db:element.getValue("preferred_planet_class_neighbor"),},
			'apply_flags_effect':{'val':lambda element,mod,db:element.getArrayTriggers('flags','set_country_flag'),},
			'remove_flags_effect':{'val':lambda element,mod,db:element.getArrayTriggers('flags','remove_country_flag'),},
		},
	),
	# 'governments':CWDatabase(
	# 	key='governments',
	# 	primary_key='government',
	# 	script_params={
	# 		'government':{'val':lambda element,mod,db:element.name,},
	# 	},
	# ),
	# 'megastructure_types':CWDatabase(
	# 	key='megastructure_types',
	# 	input_folder="common\\megastructures",
	# 	primary_key='megastructure_type',
	# 	script_params={
	# 		'megastructure_type':{'val':lambda element,mod,db:element.name,},
	# 		'build_time':{'val':lambda element,mod,db:element.getValue("build_time",default='0'),},
	# 		'alloys_cost':{'val':lambda element,mod,db:element.getElement('resources').getElement('cost').getValue('alloys',default='0'),},
	# 		'upgrade_from':{'val':lambda element,mod,db:element.getArrayContentsFirst('upgrade_from'),},
	# 		'upgrade':{'val':lambda element,mod,db:z.lookup(x.name, y, attribute='upgrade_from', default='no').name,},
	# 		'filename':{'val':lambda element,mod,db:element.filename,},
	# 		'prereq_tech':{'val':lambda element,mod,db:element.getArrayContentsFirst('prerequisites'),},
	# 		'has_prereqs_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('prerequisites','has_technology',mode='AND'),},
	# 		'unity_cost':{'val':lambda element,mod,db:element.getElement('resources').getElement('cost').getValue('unity',default='0'),},
	# 		'influence_cost':{'val':lambda element,mod,db:element.getElement('resources').getElement('cost').getValue('influence',default='0'),},
	# 		'energy_upkeep':{'val':lambda element,mod,db:element.getElement('resources').getElement('upkeep').getValue('energy',default='0'),},
	# 		'modifier':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'country_modifier',output_mode='export_modifier'),},
	# 	},
	# ),
	# 'observation_station_missions':CWDatabase(
	# 	key='observation_station_missions',
	# 	primary_key='mission',
	# 	script_params={
	# 		'mission':{'val':lambda element,mod,db:element.name,},
	# 		'icon':{'val':lambda element,mod,db:element.getValue("icon")},
	# 		'small_icon':{'val':lambda element,mod,db:element.getValue("small_icon")},
	# 		'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',root_scope='observer',from_scope='target'),},
	# 		'possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'valid',root_scope='observer',from_scope='target'),},
	# 	},
	# ),
	# 'personalities':CWDatabase(
	# 	key='personalities',
	# 	singular='personality',
	# 	primary_key='personality',
	# 	script_params={
	# 		'personality':{'val':lambda element,mod,db:element.name,},
	# 		'aggressiveness:':{'val':lambda element,mod,db:element.getValue("aggressiveness")},
	# 		'trade_willingness:':{'val':lambda element,mod,db:element.getValue("trade_willingness")},
	# 		'bravery:':{'val':lambda element,mod,db:element.getValue("bravery")},
	# 		'combat_bravery:':{'val':lambda element,mod,db:element.getValue("combat_bravery",default='0')},
	# 		'military_spending:':{'val':lambda element,mod,db:element.getValue("military_spending",default='0')},
	# 		'colony_spending:':{'val':lambda element,mod,db:element.getValue("colony_spending",default='0')},
	# 		'nap_acceptance:':{'val':lambda element,mod,db:element.getValue("nap_acceptance",default='0')},
	# 		'commercial_pact_acceptance:':{'val':lambda element,mod,db:element.getValue("commercial_pact_acceptance",default='0')},
	# 		'research_agreement_acceptance:':{'val':lambda element,mod,db:element.getValue("research_agreement_acceptance",default='0')},
	# 		'defensive_pact_acceptance:':{'val':lambda element,mod,db:element.getValue("defensive_pact_acceptance",default='0')},
	# 		'migration_pact_acceptance:':{'val':lambda element,mod,db:element.getValue("migration_pact_acceptance",default='0')},
	# 		'advanced_start_chance:':{'val':lambda element,mod,db:element.getValue("advanced_start_chance",default='0')},
	# 		'armor_ratio:':{'val':lambda element,mod,db:element.getValue("armor_ratio",default='0')},
	# 		'shields_ratio:':{'val':lambda element,mod,db:element.getValue("shields_ratio",default='0')},
	# 		'hull_ratio:':{'val':lambda element,mod,db:element.getValue("hull_ratio",default='0')},
	# 		'threat_modifier:':{'val':lambda element,mod,db:element.getValue("threat_modifier",default='0')},
	# 		'threat_others_modifier:':{'val':lambda element,mod,db:element.getValue("threat_others_modifier",default='0')},
	# 		'friction_modifier:':{'val':lambda element,mod,db:element.getValue("friction_modifier",default='0')},
	# 		'claims_modifier:':{'val':lambda element,mod,db:element.getValue("claims_modifier",default='0')},
	# 	},
	# ),
	# 'planet_classes':CWDatabase(
	# 	key='planet_classes',
	# 	singular='planet_class',
	# 	filter=lambda x:not cw.match( x.name, 'random_list' ),
	# 	primary_key='planet_class',
	# 	script_params={
	# 		'planet_class':{'val':lambda element,mod,db:element.name,},
	# 		'icon':{'val':lambda element,mod,db:element.getValue('icon'),},
	# 		'star':{'val':lambda element,mod,db:element.getValue('star'),},
	# 		'colonizable':{'val':lambda element,mod,db:element.getValue('colonizable'),},
	# 		'climate':{'val':lambda element,mod,db:element.getValue('climate'),},
	# 		'initial':{'val':lambda element,mod,db:element.getValue('initial'),},
	# 		'artificial':{'val':lambda element,mod,db:element.getValue('artificial'),},
	# 		'spawn_odds':{'val':lambda element,mod,db:element.getValue('spawn_odds'),},
	# 		'carry_cap_per_free_district':{'val':lambda element,mod,db:element.getValue('carry_cap_per_free_district'),},
	# 	},
	# ),
	'habitable_planet_classes':CWDatabase(
		key='habitable_planet_classes',
		singular='habitable_planet_class',
		input_folder=in_common('planet_classes'),
		filter=lambda x:cw.match( x.getValue('colonizable'), 'yes' ),
		primary_key='planet_class',
		script_params={
			'planet_class':{'val':lambda element,mod,db:element.name,},
			# 'icon':{'val':lambda element,mod,db:element.getValue('icon'),},
			# 'star':{'val':lambda element,mod,db:element.getValue('star'),},
			# 'colonizable':{'val':lambda element,mod,db:element.getValue('colonizable'),},
			# 'climate':{'val':lambda element,mod,db:element.getValue('climate'),},
			'initial':{'val':lambda element,mod,db:element.getValue('initial'),},
			# 'artificial':{'val':lambda element,mod,db:element.getValue('artificial'),},
			# 'spawn_odds':{'val':lambda element,mod,db:element.getValue('spawn_odds'),},
			# 'carry_cap_per_free_district':{'val':lambda element,mod,db:element.getValue('carry_cap_per_free_district'),},
		},
	),
	'policies':CWDatabase(
		key='policies',
		subelement_index_keys=['policy_category','policy'],
		singular='policy',
		primary_key='policy_id',
		subelement_name='option',
		loc_templates=[
			("inspect_policy_<policy_category>_<policy>","$policy_<policy_category>$: §Y$<policy>$§!"),
		],
		filter=lambda x: not ( (x.getValue('name')=='empty') or (x.getValue('name')=='empty_2') ), # exclude Stellaris Evolved section headers
		output_batch_key='policy_category',
		script_params={
			'policy':{'val':lambda element,mod,db:element.getValue('name'),},
			'policy_id':{ 'val':lambda element,mod,db:db.positional_id("{}_{}_{}",element,mod) },
			'policy_flag':{'val':lambda element,mod,db:element.getArrayContentsFirst( 'policy_flags', default=element.getValue('name') ),},
			'policy_potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',root_scope='country',output_filename='policy_triggers'),},
			# 'policy_possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'possible'),},
			'policy_category':{'val':lambda element,mod,db:element.parent().name,'foreign_key':('policy_categories','',[]),},
			# 'modifier':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'modifier',output_mode='export_modifier'),},
		},
		top_level=False,
		has_folder=False,
		overwrite_type='parent',
	),
	'policy_categories':CWDatabase(
		key='policy_categories',
		input_folder=in_common('policies'),
		singular='policy_category',
		primary_key='policy_category',
		filter=lambda x: not x.name.endswith('_slider') , # exclude Stellaris Evolved section headers
		script_params={
			'policy_category':{'val':lambda element,mod,db:element.name,},
			# 'category_potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential'),},
			# 'category_possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'valid'),},
		},
		subunits=['policies',],
	),
	'demands':CWDatabase(
		key='demands',
		subelement_index_keys=['faction_type','title'],
		primary_key='demand_id',
		subelement_name='demand',
		loc_templates=[
			("inspect_<mod>_<demand_id>_fulfilled","$<title>$      £approval£§G+<fulfilled_effect>§!"),
			("inspect_<mod>_<demand_id>_unfulfilled","$<unfulfilled_title>$      £approval£§R<unfulfilled_effect>§!"),
		],
		non_expanded_blocks=['potential','trigger'],
		output_batch_key='faction_type',
		script_params={
			'title':{'val':lambda element,mod,db:element.getValue('title'),},
			'demand_id':{ 'val':lambda element,mod,db:db.positional_id("{}_{}_{}",element,mod) },
			'unfulfilled_title':{'val':lambda element,mod,db:element.getValue('unfulfilled_title'),},
			'desc':{'val':lambda element,mod,db:element.getValue('desc'),},
			'fulfilled_effect':{'val':lambda element,mod,db:element.getValue('fulfilled_effect'),},
			'unfulfilled_effect':{'val':lambda element,mod,db:element.getValue('unfulfilled_effect'),},
			'demand_made_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',output_key='demand_made_trigger_{}',root_scope='faction',output_filename='demand_triggers'),},
			'demand_fulfilled_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'trigger',output_key='demand_fulfilled_trigger_{}',root_scope='faction',output_filename='demand_triggers'),},
			'faction_type':{'val':lambda element,mod,db:element.parent().name,'foreign_key':('pop_faction_types','',[]),},
		},
		top_level=False,
		has_folder=False,
		overwrite_type='parent',
	),
	'pop_faction_types':CWDatabase(
		key='pop_faction_types',
		primary_key='faction_type',
		loc_templates=[
			("inspect_<faction_type>_faction_leader_regular","§ELeader: [event_target:<faction_type>_faction.Leader.GetTitle]§! [event_target:<faction_type>_faction.Leader.GetName]"),
			("inspect_<faction_type>_faction_leader_ruler","§ELeader: [event_target:inspectee.GetRulerTitle]§! [event_target:<faction_type>_faction.Leader.GetName]"),
			("inspect_<faction_type>_faction_leader_heir","§ELeader: [event_target:<faction_type>_faction.Leader.GetHeirTitle]§! [event_target:<faction_type>_faction.Leader.GetName]"),
			("inspect_<faction_type>_faction_low_intel","      [event_target:<faction_type>_faction.GetName]      £approval£[event_target:<faction_type>_faction.GetApprovalColor][event_target:<faction_type>_faction.approval]%§!      £support£>20%"),
			("inspect_<faction_type>_faction_high_intel","      [event_target:<faction_type>_faction.GetName]      £approval£[event_target:<faction_type>_faction.GetApprovalColor][event_target:<faction_type>_faction.approval]§!      £support£§Y[event_target:<faction_type>_faction.support]§!"),
		],
		script_params={
			'faction_type':{'val':lambda element,mod,db:element.name,},
			'guiding_ethic':{'val':lambda element,mod,db:element.getValue('guiding_ethic')},
			'guiding_ethic_short':{'val':lambda element,mod,db:element.getValue('guiding_ethic').replace('ethic_','')},
			# 'can_join':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'can_join_faction','pop'),},
		},
		subunits=['demands',],
	),
	'job_swaps':CWDatabase(
		key='job_swaps',
		min_version='4.0',
		primary_key='job_swap',
		output_batch_key='base_job',
		subelement_block='swappable_data',
		icon_template = "gfx/interface/icons/jobs/job_<icon>.dds",
		subelement_index_keys = ['base_job','name'],
		script_params={
			'name':{'val':lambda element,mod,db: element.getValue( 'name', default=element.getRoot().name ),'index':'job' ,},
			'job_swap':{'val':lambda element,mod,db: getSwappableProperty( element, element.getRoot().name + "_base", db.positional_id("{}_{}_{}",element,mod) ) ,},
			'is_swap':{'val':lambda element,mod,db: cw.to_yesno(element.name=='swap_type') ,},
			'swap_trigger':{'val':lambda element,mod,db: getSwapTrigger(element,mod,db,'swap_type',"job_swap_{}",'job_swap',root_scope="planet"),},
			'icon':{'val':lambda element,mod,db: element.getValue( 'icon', default=element.getRoot().getValue('icon',default=element.getRoot().name) ) ,},
			'base_job':{'val':lambda element,mod,db:element.getRoot().name,'foreign_key':('pop_jobs','',['job','pop_category']),},
		},
		top_level=False,
		has_folder=False,
		overwrite_type='parent',
	),
	'pop_jobs':CWDatabase(
		key='pop_jobs',
		min_version='4.0',
		primary_key='job',
		icon_template = "gfx/interface/icons/jobs/job_<icon>.dds",
		output_batch_key='pop_category',
		filter=lambda x:x.hasAttribute('category'),
		script_params={
			'job':{'val':lambda element,mod,db:element.name,'index':'job'},
			'pop_category':{'val':lambda element,mod,db:element.getValue('category'),'index':'pop_category'},
			'icon':{'val':lambda element,mod,db:element.getValue('icon',default=element.name),},
			'economic_category':{'val':lambda element,mod,db:element.getElement('resources').getValue('category'),},
			# 'base_weight':{'val':lambda element,mod,db:element.GetElement('weight').getValue('weight'),},
		},
		subunits=['job_swaps',],
	),
	'relics':CWDatabase(
		key='relics',
		primary_key='relic',
		icon_template = "<texturefile>",
		script_params={
			'relic':{'val':lambda element,mod,db:element.name,},
			'sprite':{'val':lambda element,mod,db:element.getValue('portrait'),'foreign_key':('sprites','',['texturefile']),},
		},
	),
	# 'resolutions':CWDatabase(
	# 	key='resolutions',
	# 	primary_key='resolution',
	# 	array_key='resolution_types',
	# 	script_params={
	# 		'resolution':{'val':lambda element,mod,db:element.name,},
	# 		'icon':{'val':lambda element,mod,db:element.getValue('icon'),},
	# 		'target':{'val':lambda element,mod,db:element.getValue('target'),},
	# 		'harmful':{'val':lambda element,mod,db:element.getValue('harmful'),},
	# 		'sanction':{'val':lambda element,mod,db:element.getValue('sanction'),},
	# 		'fire_and_forget':{'val':lambda element,mod,db:element.getValue('fire_and_forget'),},
	# 		'level':{'val':lambda element,mod,db:element.getValue('level',default='0'),},
	# 		'target':{'val':lambda element,mod,db:element.getValue('target'),},
	# 		'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',root_scope='country'),},
	# 		'possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'allow',root_scope='country'),},
	# 		'category':{'val':lambda element,mod,db:getCaller(x).name,'foreign_key':'resolution_categories',},
	# 	},
	# 	top_level=False
	# ),
	# 'resolution_categories':CWDatabase(
	# 	key='resolution_categories',
	# 	singular='resolution_category',
	# 	primary_key='resolution_category',
	# 	script_params={
	# 		'resolution_category':{'val':lambda element,mod,db:element.name,},
	# 		'group':{'val':lambda element,mod,db:element.getValue('group')},
	# 		'category_icon':{'val':lambda element,mod,db:element.getValue('icon'),},
	# 	},
	# 	subunits=['resolutions',],
	# ),
	'ship_sizes':CWDatabase(
		key='ship_sizes',
		primary_key='ship_size',
		reverse=True,
		script_params={
			'ship_size':{'val':lambda element,mod,db:element.name,},
			'ship_class':{'val':lambda element,mod,db:element.getValue('class')},
			'icon':{'val':lambda element,mod,db:element.getValue('icon')},
			'icon_frame':{'val':lambda element,mod,db:element.getValue('icon_frame')},
			# 'fleet_slot_size':{'val':lambda element,mod,db:element.getValue('fleet_slot_size')},
			# 'size_multiplier':{'val':lambda element,mod,db:element.getValue('size_multiplier')},
			# 'designable':{'val':lambda element,mod,db:element.getValue('is_designable')},
			# 'default_design':{'val':lambda element,mod,db:element.getValue('enable_default_design')},
			# 'shipyard_construction':{'val':lambda element,mod,db:cw.to_yesno( cw.match( x.getValue("construction_type"), "starbase_shipyard" ) )},
			# 'prereq_tech':{'val':lambda element,mod,db:element.getArrayContentsFirst('prerequisites'),},
			# 'has_prereqs_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('prerequisites','has_technology',mode='AND'),},
			'defense_platforms':{'val':lambda element,mod,db:element.getElement("modifier").getValue("starbase_defense_platform_capacity_add",default="0")},
			'modules':{'val':lambda element,mod,db:element.getElement("modifier").getValue("starbase_module_capacity_add",default="0")},
			'buildings':{'val':lambda element,mod,db:element.getElement("modifier").getValue("starbase_building_capacity_add",default="0")},
		},
	),
	'starbase_sizes':CWDatabase(
		key='starbase_sizes',
		input_folder=in_common('starbase_levels'),
		primary_key='ship_size',
		reverse=True,
		script_params={
			'ship_size':{'val':lambda element,mod,db:element.getValue('ship_size'),'foreign_key':('ship_sizes','',['ship_class','icon','icon_frame','defense_platforms','modules','buildings']),},
			'starbase_level':{'val':lambda element,mod,db:element.name,},
			# 'upgrade_from':{'val':lambda element,mod,db:z.lookup( x.getValue('ship_size'), y, attribute='upgrade', default='no').getValue('ship_size'),},
			# 'upgrade':{'val':lambda element,mod,db:z.lookup( x.getValue('next_level'), y, attribute='starbase_level', default='no' ).getValue('ship_size')},
			'show_in_outliner':{'val':lambda element,mod,db:element.getValue('show_in_outliner',default='yes'),},
			# 'display_empire_shield':{'val':lambda element,mod,db:element.getValue('display_empire_shield'),},
			# 'display_map_icon':{'val':lambda element,mod,db:element.getValue('display_map_icon',default='yes'),},
			# 'level_weight':{'val':lambda element,mod,db:element.getValue('level_weight',default='0'),},
			# 'collects_trade':{'val':lambda element,mod,db:element.getValue('collects_trade',default='yes'),},
			# 'potential_home_base':{'val':lambda element,mod,db:element.getValue('display_map_icon'),},
		},
	),
	# 'approaches':CWDatabase(
	# 	key='approaches',
	# 	singular='approach',
	# 	primary_key='approach',
	# 	subelement_name='approach',
	# 	non_expanded_blocks=['potential','trigger'],
	# 	output_batch_key='situation',
	# 	script_params={
	# 		'approach':{'val':lambda element,mod,db:element.getValue('name')},
	# 		'icon':{'val':lambda element,mod,db:element.getValue('icon')},
	# 		# 'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential','situation'),},
	# 		# 'possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'allow','situation'),},
	# 		'situation':{'val':lambda element,mod,db:element.parent.name,'foreign_key':('situations','situation_',['category','end']),},
	# 	},
	# 	top_level=False,
	# 	has_folder=False,
	# 	overwrite_type='parent',
	# ),
	# 'situation_stages':CWDatabase(
	# 	key='stages',
	# 	primary_key='stage',
	# 	non_expanded_blocks=['potential','trigger'],
	# 	output_batch_key='situation',
	# 	get_subelements=getSituationStages,
	# 	script_params={
	# 		'approach':{'val':lambda element,mod,db:element.getValue('name')},
	# 		'icon':{'val':lambda element,mod,db:element.getValue('icon')},
	# 		# 'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential','situation'),},
	# 		# 'possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'allow','situation'),},
	# 		'situation':{'val':lambda element,mod,db:element.parent.name,'foreign_key':('situations','situation_',['category','end']),},
	# 	},
	# 	top_level=False,
	# 	has_folder=False,
	# 	overwrite_type='parent',
	# ),
	# 'situations':CWDatabase(
	# 	key='situations',
	# 	primary_key='situation',
	# 	script_params={
	# 		'situation':{'val':lambda element,mod,db:element.name,},
	# 		# 'complete_icon':{'val':lambda element,mod,db:element.getValue('complete_icon')},
	# 		# 'fail_icon':{'val':lambda element,mod,db:element.getValue('fail_icon')},
	# 		'category':{'val':lambda element,mod,db:element.getValue('category')},
	# 		# 'progress_direction':{'val':lambda element,mod,db:element.getValue('progress_direction')},
	# 		'end':{'val':getSituationEnd},
	# 	},
	# 	subunits=['approaches',],
	# ),
	# 'special_projects':CWDatabase(
	# 	key='special_projects',
	# 	primary_key='project',
	# 	output_batch_key='event_chain',
	# 	script_params={
	# 		'project':{'val':lambda element,mod,db:element.getValue('key'),},
	# 		'event_chain':{'val':lambda element,mod,db:element.getValue('event_chain'),},
	# 	},
	# ),
	'species_archetypes':CWDatabase(
		key='species_archetypes',
		primary_key='archetype',
		script_params={
			'archetype':{'val':lambda element,mod,db:element.name},
			# 'robotic':{'val':lambda element,mod,db:element.getValue('robotic')},
		},
	),
	'portraits':CWDatabase(
		key='portraits',
		primary_key='portrait',
		get_subelements=getPortraits,
		output_batch_key='portrait_set',
		overwrite_type='none',
		script_params={
			'portrait':{'val':lambda element,mod,db:element.value,},
			'playable_trigger':{'val':lambda element,mod,db:getPortraitTrigger(element,mod,db,'playable',nrp_value="always"),},
			'randomized_trigger':{'val':lambda element,mod,db:getPortraitTrigger(element,mod,db,'randomized',nrp_value="never"),},
			'portrait_set':{'val':lambda element,mod,db:element.getRoot().name,},
			'species_class':{'val':lambda element,mod,db:element.getRoot().getValue('species_class'),'foreign_key':('species_classes','species_class_',['archetype','randomized','playable_trigger','possible_trigger']),},
		},
		top_level=False,
		has_folder=False,
	),
	'portrait_sets':CWDatabase(
		key='portrait_sets',
		primary_key='portrait_set',
		output_batch_key='species_class',
		overwrite_type = 'merge',
		script_params={
			'portrait_set':{'val':lambda element,mod,db:element.name,},
			'species_class':{'val':lambda element,mod,db:element.getValue('species_class'),'foreign_key':('species_classes','species_class_',['archetype','randomized','playable_trigger','possible_trigger']),},
		},
		subunits=['portraits',],
	),
	# 'graphical_cultures':CWDatabase(
	# 	key='graphical_cultures',
	# 	primary_key='graphical_culture',
	# 	script_params={
	# 		'species_class':{'val':lambda element,mod,db:element.name,},
	# 		'gc_randomized':{'val':lambda element,mod,db:getYesNoTrigger(element,mod,db,'randomized',default='yes'),},
	# 	},
	# 	subunits=['portraits',],
	# ),
	'species_classes':CWDatabase(
		key='species_classes',
		primary_key='species_class',
		singular='species_class',
		overwrite_type='merge',
		script_params={
			'species_class':{'val':lambda element,mod,db:element.name,},
			'archetype':{'val':lambda element,mod,db:element.getValue('archetype'),'foreign_key':('species_archetypes','',[])},
			'randomized':{'val':lambda element,mod,db:getYesNoTrigger(element,mod,db,'randomized',default='yes',output_filename='species_class_triggers'),},
			'graphical_culture':{'val':lambda element,mod,db:element.getValue('graphical_culture')},
			'playable_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'playable',output_mode='flatten'),},
			'possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'possible',government=True,output_mode='flatten'),},
		},
	),
	'species_names':CWDatabase(
		key='species_names',
		primary_key='species_name',
		get_contents=getNestedItems,
		output_batch_key='species_class',
		script_params={
			'species_name':{'val':lambda element,mod,db:element.name,},
			'plural':{'val':lambda element,mod,db:element.getValue('plural'),},
			'home_planet':{'val':lambda element,mod,db:element.getValue('home_planet'),},
			'home_system':{'val':lambda element,mod,db:element.getValue('home_system'),},
			'name_list':{'val':lambda element,mod,db:element.getValue('name_list'),},
			'species_class':{'val':lambda element,mod,db:element.parent().name,},
		},
	),
	'species_rights_citizenship':rightsDatabase(
		'citizenship',
		'citizenship_type',
		'citizenship_types',
		'citizenship',
	),
	'species_rights_living_standards':rightsDatabase(
		'living_standards',
		'living_standard',
		'living_standards',
		'living_standards',
	),
	'species_rights_military_service':rightsDatabase(
		'military_service',
		'military_service_type',
		'military_service',
		'military_service',
	),
	'species_rights_slavery':rightsDatabase(
		'slavery',
		'slavery_type',
		'slavery_types',
		'slavery_type',
	),
	'species_rights_purge':rightsDatabase(
		'purge',
		'purge_type',
		'purge_types',
		'purge_type',
	),
	'species_rights_migration':rightsDatabase(
		'migration',
		'migration_control',
		'migration_controls',
		'migration_controls',
	),
	'species_rights_population':rightsDatabase(
		'population',
		'population_control',
		'population_controls',
		'population_controls',
	),
	'species_rights_colonization':rightsDatabase(
		'colonization',
		'colonization_control',
		'colonization_controls',
		'colonization_controls',
	),
	'species_rights_integration':rightsDatabase(
		'integration',
		'subspecies_integration_type',
		'subspecies_integration_types',
		'assimilation',
	),
	'specimens':CWDatabase(
		key='specimens',
		primary_key='specimen',
		output_batch_key='type',
		script_params={
			'specimen':{'val':lambda element,mod,db:element.name,},
			'icon':{'val':lambda element,mod,db:element.getValue('icon'),},
			'type':{'val':lambda element,mod,db:element.getValue('type'),},
			# 'rarity':{'val':lambda element,mod,db:element.getValue('rarity'),},
			'rarity_index':{'val':lambda element,mod,db:['common','rare','epic','exceptional'].index(element.getValue('rarity')),},
		},
	),
	'starbase_buildings':CWDatabase(
		key='starbase_buildings',
		primary_key='building',
		script_params={
			'building':{'val':lambda element,mod,db:element.name,},
			'icon':{'val':lambda element,mod,db:element.getValue('icon'),},
			# 'construction_days':{'val':lambda element,mod,db:element.getValue('construction_days'),},
			# 'alloys_cost':{'val':lambda element,mod,db:element.getElement('resources').getElement('cost').getValue('alloys',default='0'),},
			# 'energy_upkeep':{'val':lambda element,mod,db:element.getElement('resources').getElement('upkeep').getValue('energy',default='0'),},
			# 'prereq_tech':{'val':lambda element,mod,db:element.getElement('potential').getElement('owner').getValue('has_technology'),},
			# 'has_prereqs_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('prerequisites','has_technology',mode='AND'),},
			# 'orbital_ring_only':{'val':lambda element,mod,db:element.getElement('potential').getValue('is_orbital_ring'),},
			# 'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',root_scope='starbase',convert_cw=cleanStarbaseBuildingPotentialBlock,from_scope='country',ai_check=True),},
			# 'possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'possible',root_scope='starbase',from_scope='country',ai_check=True),},
		},
	),
	'starbase_modules':CWDatabase(
		key='starbase_modules',
		loc_templates=[
			("inspect_module_<module>","$sm_<module>$: §Y[event_target:inspected_starbase.<module>_count]§!"),
		],
		primary_key='module',
		script_params={
			'module':{'val':lambda element,mod,db:element.name,},
			'icon':{'val':lambda element,mod,db:element.getValue('icon'),},
			# 'construction_days':{'val':lambda element,mod,db:element.getValue('construction_days'),},
			# 'alloys_cost':{'val':lambda element,mod,db:element.getElement('resources').getElement('cost').getValue('alloys',default='0'),},
			# 'energy_upkeep':{'val':lambda element,mod,db:element.getElement('resources').getElement('upkeep').getValue('energy',default='0'),},
			# 'prereq_tech':{'val':lambda element,mod,db:element.getElement('potential').getElement('owner').getValue('has_technology'),},
			# 'has_prereqs_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('prerequisites','has_technology',mode='AND'),},
			# 'orbital_ring_only':{'val':lambda element,mod,db:element.getElement('potential').getValue('is_orbital_ring'),},
			# 'potential_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'potential',root_scope='starbase',from_scope='country',ai_check=True),},
			# 'possible_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'possible',root_scope='starbase',convert_cw=cleanStarbaseModulePotentialBlock,from_scope='country',ai_check=True),},
		},
	),
	'starbase_types':CWDatabase(
		key='starbase_types',
		primary_key='starbase_type',
		script_params={
			'starbase_type':{'val':lambda element,mod,db:element.name,},
		},
	),
	'technology_swaps':CWDatabase(
		key='technology_swaps',
		singular='technology_swap',
		has_folder=False,
		loc_templates=[
			("inspect_<tech_swap>_advanced","         §H$<name>$§!"),
			("inspect_<tech_swap>_advanced_desc","         $<name>_desc$"),
			("inspect_<tech_swap>","         $<name>$"),
			("inspect_<tech_swap>_desc","         $<name>_desc$"),
		],
		primary_key='tech_swap',
		icon_template = "gfx/interface/icons/technologies/<icon>.dds",
		subelement_name='technology_swap',
		get_subelements=getSwaps,
		subelement_index_keys=['name'],
		script_params={
			'name':{'val':lambda element,mod,db:getSwappableProperty(element,element.name,element.getValue('name')),},
			'tech_swap':{'val':lambda element,mod,db:getSwappableProperty(element,element.name+"_base",db.positional_id("swap_{}_{}",element,mod)),},
			'icon':{'val':lambda element,mod,db:getSwappableName(element,'inherit_icon'),},
			'is_swap':{'val':lambda element,mod,db:getSwappableProperty(element,'no','yes'),},
			'swap_trigger':{'val':lambda element,mod,db: getSwapTrigger(element,mod,db,'technology_swap','tech_swap_{}','technology_swap'),},
			'area':{'val':lambda element,mod,db: defaultToParent(element,'area').getValue('area').lower(),},
			'category':{'val':lambda element,mod,db:defaultToParent(element,'category').getArrayContentsFirst("category"),'index':'tech_cat'},
			'base_tech':{'val':lambda element,mod,db:element.getRoot().name,'foreign_key':('technology','',['tech','start_tech','starting_potential','cost','background'])},
		},
		top_level=False,
		overwrite_type='parent',
		output_batch_key='area'
	),
	'technology':CWDatabase(
		key='technology',
		singular='technology',
		primary_key='tech',
		icon_template = "gfx/interface/icons/technologies/<icon>.dds",
		output_batch_key='area',
		subunits = ['technology_swaps'],
		script_params={
			'tech':{'val':lambda element,mod,db:element.name,},
			'area':{'val':lambda element,mod,db:element.getValue('area').lower(),},
			'icon':{'val':lambda element,mod,db:element.getValue('icon',default=element.name).replace('t_space_construction',element.name),},
			'category':{'val':lambda element,mod,db:element.getArrayContentsFirst("category"),'index':'tech_cat'},
			'start_tech':{'val':lambda element,mod,db:element.getValue('start_tech'),},
			'starting_potential':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'starting_potential',output_mode='flatten'),},
			# 'tier':{'val':lambda element,mod,db:element.getValue('tier',default='0'),},
			'cost':{'val':lambda element,mod,db:getNumberOrValue(element,mod,db,'cost'),},
			# 'insight':{'val':lambda element,mod,db:element.getValue('is_insight'),},
			# 'rare':{'val':lambda element,mod,db:element.getValue('is_rare'),},
			# 'dangerous':{'val':lambda element,mod,db:element.getValue('is_dangerous'),},
			'background':{'val':getTechBackground,},
			# 'modifier':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'modifier',output_mode='export_modifier'),},
		},
	),
	'technology_categories':CWDatabase(
		key='technology_categories',
		singular='technology_category',
		input_folder="common\\technology\\category",
		primary_key='tech_cat',
		icon_template = "<icon>",
		loc_templates=[
			("inspect_<tech_cat>","            $<tech_cat>$: $ie_<area>_color$:[event_target:inspectee.tech_power_<tech_cat>]§! (our power: $ie_<area>_color$[Root.tech_power_<tech_cat>]§!)"),
		],
		script_params={
			'tech_cat':{'val':lambda element,mod,db:element.name,'index':'tech_cat'},
			'icon':{'val':lambda element,mod,db:element.getValue('icon'),},
			'area':{'val':get_tech_cat_area,},
		},
	),
	'traditions':CWDatabase(
		key='traditions',
		primary_key='tradition',
		array_key='traditions',
		get_subelements=getTraditions,
		output_batch_key='tradition_category',
		subelement_index_keys=['name'],
		script_params={
			'name':{'val':lambda element,mod,db:getSwappableName(element,'inherit_name'),},
			'icon':{'val':lambda element,mod,db:getSwappableName(element,'inherit_icon'),},
			'is_swap':{'val':lambda element,mod,db:getSwappableProperty(element,'no','yes'),},
			'inherits_effect':{'val':lambda element,mod,db:element.getValue('inherit_effects'),},
			'base_tradition':{'val':lambda element,mod,db:element.getRoot().name,},
			'adopt':{'val':lambda element,mod,db:element.getRoot().metadata['adopt'],},
			'finish':{'val':lambda element,mod,db:element.getRoot().metadata['finish'],},
			'swap_trigger':{'val':lambda element,mod,db: getSwapTrigger(element,mod,db,'tradition_swap','tradition_swap_{}','tradition_swap'),},
			'tradition_category':{'val':lambda element,mod,db:getCaller(element.getRoot()).name,'foreign_key':('tradition_categories','category_',[]),},
			# 'modifier':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'modifier',output_mode='export_modifier'),},
			'tradition':{'val':lambda element,mod,db:getSwappableProperty(element,element.name,element.getValue('name',default=db.positional_id("swap_{}_{}",element,mod))),},
		},
		top_level=False
	),
	'tradition_categories':CWDatabase(
		key='tradition_categories',
		singular='tradition_category',
		loc_templates=[
			("inspect_tradition_cat_<tradition_category>","      $<tradition_category>$: §Y[event_target:inspectee.<tradition_category>_traditions]/5§!"),
		],
		primary_key='tradition_category',
		script_params={
			'tradition_category':{'val':lambda element,mod,db:element.name,},
			'start_tradition':{'val':lambda element,mod,db:element.getValue('adoption_bonus'),},
			'finish_tradition':{'val':lambda element,mod,db:element.getValue('finish_bonus'),},
		},
		subunits=['traditions'],
	),
	'species_traits':CWDatabase(
		key='species_traits',
		input_folder="common\\traits",
		additional_templates=[('species_trait_option_text','utf-8-sig')],
		filter=lambda x:x.hasAttribute('allowed_archetypes'),
		primary_key='trait',
		# icon_template = "<icon>",
		script_params={
			'trait':{'val':lambda element,mod,db:element.name,},
			'icon':{'val':lambda element,mod,db:element.getValue("icon",default="gfx/interface/icons/traits/{}.dds".format(element.name)),},
			'cost':{'val':lambda element,mod,db:element.getValueBase("cost"),},
			'cost_sign':{'val':getSign,},
			'initial':{'val':lambda element,mod,db:element.getValue("initial",default='yes'),},
			'randomized':{'val':lambda element,mod,db:element.getValue("randomized",default='yes'),},
			# 'advanced_trait':{'val':lambda element,mod,db:element.getValue("advanced_trait"),},
			# 'trait_type':{'val':getTraitType,},
			# 'uplifters_can_remove':{'val':lambda element,mod,db:element.getElement('species_possible_remove').getValue('can_remove_presapient_genetic_traits'),},
			'no_opposites_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('opposites','has_trait',mode='NOR',default='always = yes'),},
			'allowed_archetypes_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('allowed_archetypes','is_archetype',mode='OR',default='always = yes'),},
			'species_class_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('species_class','is_species_class',mode='OR',default='always = yes'),},
			'portrait_override_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('portrait_override','species_portrait',mode='OR',default='always = no'),},
			'allowed_planet_classes_planet_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('allowed_planet_classes','is_planet_class',mode='OR',default='always = yes'),},
			'allowed_planet_classes_preference_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('allowed_planet_classes','ideal_planet_class',mode='OR',default='always = yes'),},
			'allowed_origins_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('allowed_origins','has_origin',mode='OR',default='always = yes'),},
			'allowed_ethics_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('allowed_ethics','has_ethic',mode='OR',default='always = yes'),},
			'no_forbidden_ethics_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('forbidden_ethics','has_ethic',mode='NOR',default='always = yes'),},
			# 'potential_add_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'species_potential_add',root_scope='species',from_scope='country',convert_cw=cleanTraitPotentialAddBlock),},
			# 'possible_remove_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'species_possible_remove',root_scope='species',from_scope='country',convert_cw=cleanTraitPossibleRemoveBlock),},
		},
	),
	'leader_traits':CWDatabase(
		key='leader_traits',
		input_folder="common\\traits",
		filter=lambda x:x.hasAttribute('leader_class'),
		primary_key='trait',
		loc_templates=[
			("<trait>_and_break","§Y§$<trait>§!§$\n"),
			("<trait>_icon","£<trait>£\n"),
		],
		additional_templates=[('leader_trait_tooltip','utf-8')],
		script_params={
			'trait':{'val':lambda element,mod,db:element.name,},
			'base_trait':{'val':getBaseTrait,},
			'tier':{'val':getTraitTier,},
			# 'cost':{'val':lambda element,mod,db:element.getElement("cost").getValue("base",default="0"),},
			# 'allowed_leader_class_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('leader_class','leader_class',mode='OR')},
			# 'no_opposites_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('opposites','has_trait',mode='NOR'),'default':'always = yes'},
			# 'initial':{'val':lambda element,mod,db:element.getValue("initial",default='yes'),},
			# 'starting_ruler_trait':{'val':lambda element,mod,db:element.getValue("starting_ruler_trait"),},
			# 'randomized':{'val':lambda element,mod,db:element.getValue("randomized",default='yes'),},
			# 'veteran_class_locked_trait':{'val':lambda element,mod,db:element.getValue("veteran_class_locked_trait"),},
			# 'subclass_trait':{'val':lambda element,mod,db:element.getValue("subclass_trait"),},
			# 'councilor_trait':{'val':lambda element,mod,db:element.getValue("councilor_trait"),},
			# 'is_councilor_trait_for_ruler':{'val':lambda element,mod,db:element.getValue("is_councilor_trait_for_ruler"),},
			# 'potential_add_trigger':{'val':lambda element,mod,db:generateBlockString(element,mod,db,'leader_potential_add',root_scope='leader',from_scope='country'),},
			# 'replaces_trait':{'val':lambda element,mod,db:element.getArrayContentsFirst('replace_traits'),},
		},
	),
	'starting_ruler_traits':CWDatabase(
		key='starting_ruler_traits',
		input_folder="common\\traits",
		filter=lambda x:cw.match( x.getValue('starting_ruler_trait'), 'yes' ),
		primary_key='trait',
		script_params={
			'trait':{'val':lambda element,mod,db:element.name,'foreign_key':('leader_traits','',[])},
			'for_legendary_leader':{'val':lambda element,mod,db:cw.to_yesno( element.hasAttribute('allowed_origins') )},
			'cost':{'val':lambda element,mod,db:element.getValueBase("cost"),},
			'allowed_origins_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('allowed_origins','has_origin',mode='OR',default='always = yes')},
			'no_forbidden_origins_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('forbidden_origins','has_origin',mode='NOR',default='always = yes')},
			'allowed_ethics_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('allowed_ethics','has_ethic',mode='OR',default='always = yes')},
			'allowed_leader_class_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('leader_class','leader_class',mode='OR',default='always = yes')},
			'no_opposites_trigger':{'val':lambda element,mod,db:element.getArrayTriggers('opposites','has_trait',mode='NOR',default='always = yes')},
		},
	),
	# 'war_goals':CWDatabase(
	# 	key='war_goals',
	# 	primary_key='wargoal',
	# 	script_params={
	# 		'wargoal':{'val':lambda element,mod,db:element.name,},
	# 		'total_war':{'val':lambda element,mod,db:element.getValue("total_war"),},
	# 		'defender_wargoal':{'val':lambda element,mod,db:element.getValue("set_defender_wargoal"),},
	# 		'surrender_acceptance':{'val':lambda element,mod,db:element.getValue("surrender_acceptance",default='0'),},
	# 		'war_exhaustion':{'val':lambda element,mod,db:element.getValue("war_exhaustion",default='1'),},
	# 		'can_create_country':{'val':lambda element,mod,db:element.getValue("release_occupied_systems_on_status_quo",),},
	# 		'cede_claims':{'val':lambda element,mod,db:element.getValue("cede_claims",default='yes'),},
	# 		'casus_belli':{'val':lambda element,mod,db:element.getValue("casus_belli"),'foreign_key':'casus_belli',},
	# 	},
	# ),
	'10':numberedEntryGenerator(10),
	'25':numberedEntryGenerator(25,[('support_governor_candidate_text','utf-8-sig')]),
	'50':numberedEntryGenerator(50),
	'100':numberedEntryGenerator(100),
	'250':numberedEntryGenerator(
		250,
		loc_templates=[
			("inspect_starbase_<N>","event_target:inspectee_starbase_<N>.GetName] - [event_target:inspectee_starbase_<N>.GetStarbaseType]"),
		],
		additional_templates=[('support_faction_leader_text','utf-8-sig')]
	),
	'500':numberedEntryGenerator(500),
}

if debug_dbs is not None:
	buffer = {}
	for db in debug_dbs:
		buffer[db] = databases[db]
	databases = buffer

template_list = open("Templates2.txt",mode='r').read().split('\n\n<<<')
templates = { }
for template in template_list[1:]:
	template = template.split('>>>')
	templates[template[0]] = template[1]

exported_modifier_names_path = os.path.join('Autogenerated','exported_modifier_names.txt')
exported_modifier_names_file = open(exported_modifier_names_path,'w')
exported_modifier_names_file.write('')
exported_modifier_names_file.close()

for db in databases.values():
	db.setup()

for db in databases.values():
	if db.has_folder:
		db.readFiles()

for db in databases.values():
	if db.top_level:
		db.processCW()

for db in databases.values():
	if db.overwrite_type == 'parent':
		for dbe in db.db_elements:
			dbe.overwrites = dbe.parent.overwrites.copy()

# for db_key in databases:
# 	db = databases[db_key]
# 	for i in range(len(db.db_elements)):
# 		db.db_elements[i].numeric_id = i

for db in databases.values():
	if db.can_write:
		db.mergeDuplicates()
		db.write(heavy=True)
		db.write(heavy=False)

for destination in exported_blocks:
	exported_blocks[destination].write()

def all_compat_vars_0():
	for mod in mod_sequence:
		if (mod.compat_var is not None) and not (mod.is_base):
			yield f"@{mod.compat_var} = 0\n"

def id_variables():
	for id_key in element_indices:
		yield f"{id_key} = {element_indices[id_key]}\n"

scripted_variables_file = os.path.join( scripted_variables_folder, 'zzz_rst_compatability_variables.txt' )
generate_file(all_compat_vars_0,scripted_variables_file)
id_variables_file = os.path.join( scripted_variables_folder, 'rst_id_variables.txt' )
generate_file(id_variables,id_variables_file)

with open(persistent_data_file,'w') as file:
	json.dump(element_indices,file)

# logfile.close()