// Mock implementations for entity-management APIs used by index.vue
// These simulate network calls and return objects compatible with backend responses.

export interface ApiResponse<T = any> {
	code: number
	msg?: string
	data?: T
}

const sleep = (ms = 200) => new Promise((resolve) => setTimeout(resolve, ms))

export async function addEntity(data: Record<string, any>): Promise<ApiResponse> {
	await sleep()
	return {
		code: 200,
		msg: '操作成功',
		data: { id: String(Date.now()), ...data }
	}
}

export async function updateEntityById(data: Record<string, any>): Promise<ApiResponse> {
	await sleep()
	return {
		code: 200,
		msg: '操作成功',
		data
	}
}

export async function deleteEntity(id: string | number): Promise<ApiResponse> {
	await sleep()
	return {
		code: 200,
		msg: '操作成功',
		data: { id }
	}
}

// Mock of getWeaponResource and its type, aligned with expected backend response
export interface WeaponResourceVo {
	name?: string
	compressUrl?: string
}

export async function getWeaponResource(id: string | number | undefined): Promise<ApiResponse<WeaponResourceVo>> {
	await sleep()
	return {
		code: 200,
		msg: '操作成功',
		data: {
			name: typeof id !== 'undefined' ? `resource-${id}` : 'resource-demo',
			compressUrl: '/mock/resources/demo.zip'
		}
	}
}
